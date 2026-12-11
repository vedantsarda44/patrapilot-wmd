import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType, SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

try:
    from backend.app.experiments import (
        CONTROL_VARIANT,
        EXPERT_VARIANT,
        FLAG_NAME,
        SUCCESS_EVENT_NAME,
        ExperimentClient,
        ExperimentDegradedError,
        ExperimentFatalError,
        anonymous_identity,
    )
except ModuleNotFoundError:
    from app.experiments import (
        CONTROL_VARIANT,
        EXPERT_VARIANT,
        FLAG_NAME,
        SUCCESS_EVENT_NAME,
        ExperimentClient,
        ExperimentDegradedError,
        ExperimentFatalError,
        anonymous_identity,
    )

try:
    from simulations.run_api_calibration import make_synthetic_document
    from simulations import record_independent_successes
except ModuleNotFoundError:
    from backend.simulations.run_api_calibration import make_synthetic_document
    from backend.simulations import record_independent_successes


CASE_ID = "f25a20c2f7334b2dbadf0e63bc4824bf"


class FakeFlag:
    def __init__(self, variant=EXPERT_VARIANT, *, value=CONTROL_VARIANT, enabled=True, enrolled=True):
        self.enabled = enabled
        self.value = value
        self.variant = variant
        self.experiment = SimpleNamespace(id=42, in_experiment=enrolled)


class FakeIdentityFlags:
    def __init__(self, flag):
        self.flag = flag

    def get_flag(self, _feature_name):
        return self.flag


class FakeSDK:
    def __init__(self, flag=None, *, fail_assignment=False, fail_close=False):
        self.flag = flag or FakeFlag()
        self.fail_assignment = fail_assignment
        self.fail_close = fail_close
        self.identities = []
        self.exposures = []
        self.events = []
        self.flush_count = 0
        self.close_count = 0

    def get_identity_flags(self, identifier):
        self.identities.append(identifier)
        if self.fail_assignment:
            raise RuntimeError("private endpoint details must not escape")
        return FakeIdentityFlags(self.flag)

    def track_exposure_event(self, **kwargs):
        self.exposures.append(kwargs)

    def track_event(self, event, **kwargs):
        self.events.append((event, kwargs))

    def flush_events(self):
        self.flush_count += 1

    def close(self):
        self.close_count += 1
        if self.fail_close:
            raise RuntimeError("private endpoint details must not escape")


class ExperimentClientTests(TestCase):
    def test_default_mode_is_control_without_contacting_flagsmith(self):
        with patch.dict("os.environ", {}, clear=True):
            client = ExperimentClient.from_env()

        assignment = client.assignment_for_case(CASE_ID)
        self.assertEqual(client.mode, "unconfigured")
        self.assertEqual(assignment.variant, CONTROL_VARIANT)
        self.assertFalse(assignment.exposed)
        self.assertFalse(assignment.experiment_active)

    def test_fixture_mode_is_explicit_and_does_not_claim_exposure(self):
        with patch.dict(
            "os.environ",
            {"PATRA_EXPERIMENT_MODE": "fixture", "PATRA_EXPERIMENT_FIXTURE_VARIANT": "expert"},
            clear=True,
        ):
            client = ExperimentClient.from_env()

        assignment = client.assignment_for_case(CASE_ID)
        self.assertEqual(assignment.variant, EXPERT_VARIANT)
        self.assertEqual(assignment.mode, "fixture")
        self.assertFalse(assignment.exposed)
        self.assertFalse(assignment.experiment_active)

    def test_identity_is_stable_and_does_not_reveal_case_uuid(self):
        first = anonymous_identity(CASE_ID)
        second = anonymous_identity(CASE_ID)
        other = anonymous_identity("2cc570cc544c4db8b85e98475ec50988")

        self.assertEqual(first, second)
        self.assertNotEqual(first, other)
        self.assertTrue(first.startswith("pp_"))
        self.assertNotIn(CASE_ID, first)
        with self.assertRaises(ValueError):
            anonymous_identity("Synthetic Applicant Name")

    def test_live_assignment_uses_one_anonymous_identity_for_flag_and_exposure(self):
        sdk = FakeSDK()
        client = ExperimentClient(mode="flagsmith", sdk_client=sdk)

        first = client.assignment_for_case(CASE_ID)
        again = client.assignment_for_case(CASE_ID)

        self.assertEqual(first, again)
        self.assertEqual(first.variant, EXPERT_VARIANT)
        self.assertTrue(first.exposed)
        self.assertTrue(first.experiment_active)
        self.assertEqual(sdk.identities, [anonymous_identity(CASE_ID)])
        self.assertEqual(len(sdk.exposures), 1)
        exposure = sdk.exposures[0]
        self.assertEqual(exposure["feature_name"], FLAG_NAME)
        self.assertEqual(exposure["identifier"], sdk.identities[0])
        self.assertEqual(exposure["value"], EXPERT_VARIANT)
        self.assertEqual(exposure["metadata"], {"experiment_id": 42})
        self.assertNotIn(CASE_ID, repr(exposure))

    def test_live_control_variant_is_recorded_as_control_exposure(self):
        sdk = FakeSDK(FakeFlag(CONTROL_VARIANT, value=CONTROL_VARIANT))
        client = ExperimentClient(mode="flagsmith", sdk_client=sdk)

        assignment = client.assignment_for_case(CASE_ID)

        self.assertEqual(assignment.variant, CONTROL_VARIANT)
        self.assertTrue(assignment.exposed)
        self.assertEqual(len(sdk.exposures), 1)
        self.assertEqual(sdk.exposures[0]["value"], CONTROL_VARIANT)

    def test_missing_variant_is_rejected_even_when_flag_value_is_control(self):
        sdk = FakeSDK(FakeFlag(variant=None, value=CONTROL_VARIANT))
        client = ExperimentClient(mode="flagsmith", sdk_client=sdk)

        with self.assertRaises(ExperimentFatalError) as raised:
            client.assignment_for_case(CASE_ID)

        self.assertEqual(raised.exception.code, "invalid_flagsmith_variation_key")
        self.assertEqual(sdk.exposures, [])

    def test_non_enrolled_identity_receives_baseline_without_exposure(self):
        sdk = FakeSDK(FakeFlag(enrolled=False))
        client = ExperimentClient(mode="flagsmith", sdk_client=sdk)

        assignment = client.assignment_for_case(CASE_ID)

        self.assertEqual(assignment.variant, CONTROL_VARIANT)
        self.assertFalse(assignment.exposed)
        self.assertEqual(sdk.exposures, [])

    def test_runtime_assignment_failure_is_a_typed_degradation(self):
        client = ExperimentClient(mode="flagsmith", sdk_client=FakeSDK(fail_assignment=True))

        with self.assertRaises(ExperimentDegradedError) as raised:
            client.assignment_for_case(CASE_ID)

        self.assertEqual(raised.exception.code, "flagsmith_assignment_failed")
        self.assertNotIn("private endpoint", str(raised.exception))

    def test_invalid_live_variation_is_fatal_to_the_experiment(self):
        client = ExperimentClient(mode="flagsmith", sdk_client=FakeSDK(FakeFlag("treatment")))

        with self.assertRaises(ExperimentFatalError) as raised:
            client.assignment_for_case(CASE_ID)

        self.assertEqual(raised.exception.code, "invalid_flagsmith_variation_key")

    def test_live_mode_requires_an_environment_key(self):
        with patch.dict("os.environ", {"PATRA_EXPERIMENT_MODE": "flagsmith"}, clear=True):
            with self.assertRaises(ExperimentFatalError) as raised:
                ExperimentClient.from_env()

        self.assertEqual(raised.exception.code, "missing_flagsmith_environment_key")

    def test_live_mode_requires_a_durable_success_ledger(self):
        environment = {
            "PATRA_EXPERIMENT_MODE": "flagsmith",
            "FLAGSMITH_ENVIRONMENT_KEY": "unit-test-key",
            "PATRA_EXPERIMENT_RUN_ID": "unit-test-run",
        }
        with patch.dict("os.environ", environment, clear=True):
            with self.assertRaises(ExperimentFatalError) as raised:
                ExperimentClient.from_env()

        self.assertEqual(raised.exception.code, "missing_success_ledger_path")

    def test_live_mode_requires_a_safe_explicit_run_id(self):
        environment = {
            "PATRA_EXPERIMENT_MODE": "flagsmith",
            "FLAGSMITH_ENVIRONMENT_KEY": "unit-test-key",
            "PATRA_EXPERIMENT_LEDGER_PATH": "unit-test-ledger.sqlite3",
        }
        with patch.dict("os.environ", environment, clear=True):
            with self.assertRaises(ExperimentFatalError) as raised:
                ExperimentClient.from_env()
        self.assertEqual(raised.exception.code, "missing_experiment_run_id")

        environment["PATRA_EXPERIMENT_RUN_ID"] = "unsafe run id"
        with patch.dict("os.environ", environment, clear=True):
            with self.assertRaises(ExperimentFatalError) as raised:
                ExperimentClient.from_env()
        self.assertEqual(raised.exception.code, "invalid_experiment_run_id")

    def test_live_mode_fails_closed_when_sdk_dependency_is_missing(self):
        with patch.dict(
            "os.environ",
            {
                "PATRA_EXPERIMENT_MODE": "flagsmith",
                "FLAGSMITH_ENVIRONMENT_KEY": "unit-test-key",
                "PATRA_EXPERIMENT_LEDGER_PATH": "unit-test-ledger.sqlite3",
                "PATRA_EXPERIMENT_RUN_ID": "unit-test-run",
            },
            clear=True,
        ), patch.dict(sys.modules, {"flagsmith": None}):
            with self.assertRaises(ExperimentFatalError) as raised:
                ExperimentClient.from_env()

        self.assertEqual(raised.exception.code, "flagsmith_sdk_not_installed")

    def test_live_sdk_setup_uses_the_event_processor_api_shape(self):
        captured = {}

        class FakeEventProcessorConfig:
            def __init__(self, *, events_api_url):
                self.events_api_url = events_api_url

        class FakeFlagsmith:
            def __init__(self, **kwargs):
                captured.update(kwargs)

        module = ModuleType("flagsmith")
        module.EventProcessorConfig = FakeEventProcessorConfig
        module.Flagsmith = FakeFlagsmith
        environment = {
            "PATRA_EXPERIMENT_MODE": "flagsmith",
            "FLAGSMITH_ENVIRONMENT_KEY": "unit-test-key",
            "FLAGSMITH_API_URL": "https://flagsmith.invalid/api/v1/",
            "FLAGSMITH_EVENTS_URL": "https://events.invalid/api/",
            "PATRA_EXPERIMENT_LEDGER_PATH": "unit-test-ledger.sqlite3",
            "PATRA_EXPERIMENT_RUN_ID": "unit-test-run",
        }
        with patch.dict("os.environ", environment, clear=True), patch.dict(sys.modules, {"flagsmith": module}):
            client = ExperimentClient.from_env()

        self.assertEqual(client.mode, "flagsmith")
        self.assertTrue(captured["enable_events"])
        self.assertEqual(captured["api_url"], environment["FLAGSMITH_API_URL"])
        self.assertEqual(captured["event_processor_config"].events_api_url,
                         environment["FLAGSMITH_EVENTS_URL"])

    def test_installed_flagsmith_sdk_runs_against_a_local_mock_transport(self):
        try:
            import flagsmith  # noqa: F401
        except ImportError:
            self.skipTest("The optional Flagsmith event SDK is not installed.")

        requests_seen = []

        class MockFlagsmithHandler(BaseHTTPRequestHandler):
            def log_message(self, _format, *_args):
                return

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(length)
                payload = json.loads(body)
                requests_seen.append((self.path, payload))
                if self.path == "/api/v1/identities/":
                    response = {
                        "flags": [{
                            "feature": {"id": 9, "name": FLAG_NAME},
                            "feature_state_value": "expert",
                            "enabled": True,
                            "variant": EXPERT_VARIANT,
                            "metadata": {"experiment": {
                                "id": 42, "name": "local-only", "in_experiment": True,
                            }},
                        }],
                    }
                    status = 200
                elif self.path == "/api/v1/events":
                    response = {"accepted": True}
                    status = 202
                else:
                    response = {"detail": "not found"}
                    status = 404
                encoded = json.dumps(response).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)

        server = ThreadingHTTPServer(("127.0.0.1", 0), MockFlagsmithHandler)
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        base_url = f"http://127.0.0.1:{server.server_port}"
        try:
            with TemporaryDirectory() as directory, patch.dict(
                "os.environ",
                {
                    "PATRA_EXPERIMENT_MODE": "flagsmith",
                    "FLAGSMITH_ENVIRONMENT_KEY": "local-only-test-key",
                    "FLAGSMITH_API_URL": f"{base_url}/api/v1/",
                    "FLAGSMITH_EVENTS_URL": f"{base_url}/api/",
                    "PATRA_EXPERIMENT_LEDGER_PATH": str(Path(directory) / "ledger.sqlite3"),
                    "PATRA_EXPERIMENT_RUN_ID": "mock-transport-test",
                },
                clear=True,
            ):
                client = ExperimentClient.from_env()
                try:
                    assignment = client.assignment_for_case(CASE_ID)
                    result = client.record_success(CASE_ID, assignment=assignment)
                    client.flush_events()
                finally:
                    client.close()
        finally:
            server.shutdown()
            server.server_close()
            server_thread.join(timeout=2)

        self.assertTrue(assignment.exposed)
        self.assertTrue(result.queued_to_sdk)
        self.assertEqual(requests_seen[0][0], "/api/v1/identities/")
        self.assertEqual(requests_seen[1][0], "/api/v1/events")
        events = requests_seen[1][1]["events"]
        self.assertEqual({event["event"] for event in events}, {"$flag_exposure", SUCCESS_EVENT_NAME})
        self.assertTrue(all(event["identifier"] == anonymous_identity(CASE_ID) for event in events))
        self.assertNotIn(CASE_ID, json.dumps(requests_seen))

    def test_fixture_assignment_never_queues_a_conversion(self):
        with TemporaryDirectory() as directory:
            sdk = FakeSDK()
            client = ExperimentClient(
                mode="flagsmith",
                sdk_client=sdk,
                success_ledger_path=Path(directory) / "event-ledger.sqlite3",
            )

            result = client.record_success(
                CASE_ID,
                assignment={"mode": "fixture", "variant": "expert", "exposed": False},
            )

        self.assertFalse(result.queued_to_sdk)
        self.assertEqual(result.status, "case_has_no_live_exposure")
        self.assertEqual(sdk.events, [])

    def test_scoring_runner_never_sends_fixture_success_even_with_emit_requested(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            assignment_path = root / "assignments.jsonl"
            scores_path = root / "scores.jsonl"
            receipt_path = root / "receipt.jsonl"
            assignment_path.write_text(json.dumps({
                "packet_id": "packet-fixture",
                "run_id": "fixture-run",
                "phase": "final",
                "case_id": CASE_ID,
                "assignment": {"mode": "fixture", "variant": "expert", "exposed": False},
                "valid_session": True,
                "exposed": False,
            }) + "\n", encoding="utf-8")
            scores_path.write_text(json.dumps({
                "packet_id": "packet-fixture",
                "rubric_version": "rubric-v1",
                "pass_threshold": 80,
                "score": 95,
                "critical_error": False,
                "case_evaluation_passed": True,
            }) + "\n", encoding="utf-8")
            argv = [
                "record_independent_successes.py",
                "--assignment-map", str(assignment_path),
                "--scores", str(scores_path),
                "--rubric-version", "rubric-v1",
                "--emit",
                "--output", str(receipt_path),
            ]
            with patch("sys.argv", argv), patch.object(
                record_independent_successes.ExperimentClient,
                "from_env",
                side_effect=AssertionError("fixture scores must not construct a live client"),
            ):
                self.assertEqual(record_independent_successes.main(), 0)

            receipt = json.loads(receipt_path.read_text(encoding="utf-8").splitlines()[0])
            self.assertEqual(receipt["status"], "pass_not_eligible_no_live_exposure")

    def test_synthetic_document_helper_produces_real_pdf_and_png_payloads(self):
        try:
            import pymupdf as fitz
            from PIL import Image
            from io import BytesIO
        except ImportError as exc:
            self.skipTest(f"Image/PDF dependencies are unavailable: {type(exc).__name__}")

        filename, mime_type, pdf = make_synthetic_document({"content": "Applicant name: Synthetic Applicant"})
        self.assertTrue(filename.endswith(".pdf"))
        self.assertEqual(mime_type, "application/pdf")
        self.assertTrue(pdf.startswith(b"%PDF-"))
        with fitz.open(stream=pdf, filetype="pdf") as document:
            self.assertIn("SYNTHETIC TEST DOCUMENT", document[0].get_text())

        filename, mime_type, png = make_synthetic_document({"format": "png", "content": "Synthetic Applicant"})
        self.assertTrue(filename.endswith(".png"))
        self.assertEqual(mime_type, "image/png")
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        with Image.open(BytesIO(png)) as image:
            image.verify()

    def test_calibration_and_heldout_banks_are_separate_and_unscored(self):
        simulations = Path(__file__).resolve().parents[2] / "simulations"
        calibration = json.loads((simulations / "case_bank_v1.json").read_text(encoding="utf-8"))
        heldout = json.loads((simulations / "case_bank_holdout_v1.json").read_text(encoding="utf-8"))

        calibration_ids = {case["id"] for case in calibration["cases"]}
        heldout_ids = {case["id"] for case in heldout["cases"]}
        self.assertEqual(len(calibration_ids), 31)
        self.assertEqual(len(heldout_ids), 10)
        self.assertFalse(calibration_ids & heldout_ids)
        self.assertEqual(calibration["status"], "calibration_only_no_outcomes")
        self.assertEqual(heldout["status"], "held_out_unrun_no_outcomes")
        self.assertTrue(heldout["not_used_for_prompt_tuning"])
        self.assertTrue(calibration["synthetic_only"] and heldout["synthetic_only"])

    def test_primary_success_is_deduplicated_by_durable_ledger(self):
        with TemporaryDirectory() as directory:
            ledger = Path(directory) / "event-ledger.sqlite3"
            sdk = FakeSDK()
            client = ExperimentClient(mode="flagsmith", sdk_client=sdk,
                                     success_ledger_path=ledger, run_id="calibration-1")

            first = client.record_success(CASE_ID)
            duplicate = client.record_success(CASE_ID)

            self.assertTrue(first.queued_to_sdk)
            self.assertEqual(first.status, "queued_to_sdk")
            self.assertFalse(duplicate.queued_to_sdk)
            self.assertEqual(duplicate.status, "duplicate_success_suppressed")
            self.assertEqual(len(sdk.events), 1)
            event, options = sdk.events[0]
            self.assertEqual(event, SUCCESS_EVENT_NAME)
            self.assertEqual(options, {"identifier": anonymous_identity(CASE_ID)})
            self.assertNotIn(CASE_ID, ledger.read_bytes().decode("latin-1"))

    def test_success_is_not_emitted_without_a_live_exposure(self):
        with TemporaryDirectory() as directory:
            sdk = FakeSDK(FakeFlag(enrolled=False))
            client = ExperimentClient(mode="flagsmith", sdk_client=sdk,
                                     success_ledger_path=Path(directory) / "event-ledger.sqlite3")

            result = client.record_success(CASE_ID)

        self.assertFalse(result.queued_to_sdk)
        self.assertEqual(result.status, "case_has_no_live_exposure")
        self.assertEqual(sdk.events, [])

    def test_close_is_idempotent_and_reports_degradation_without_sdk_details(self):
        sdk = FakeSDK(fail_close=True)
        client = ExperimentClient(mode="flagsmith", sdk_client=sdk)

        with self.assertRaises(ExperimentDegradedError) as raised:
            client.close()
        client.close()

        self.assertEqual(raised.exception.code, "flagsmith_client_close_failed")
        self.assertNotIn("private endpoint", str(raised.exception))
        self.assertEqual(sdk.close_count, 1)
