"""Collect actual synthetic consultation outputs from the PatraPilot API.

This script does not score responses, create Flagsmith resources, or change an
experiment. Calibration is blocked against a live Flagsmith environment so
smoke traffic cannot contaminate the final run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
from datetime import datetime, timezone
from pathlib import Path
from collections import Counter
from uuid import uuid4

import httpx


REPO_ROOT = Path(__file__).resolve().parents[1]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def make_synthetic_pdf(content: str) -> bytes:
    try:
        import pymupdf as fitz
    except ImportError as exc:
        raise RuntimeError("PDF generation requires the backend PyMuPDF dependency.") from exc

    with fitz.open() as document:
        page = document.new_page()
        page.insert_text((48, 28), "SYNTHETIC TEST DOCUMENT - NOT FOR SUBMISSION", fontsize=9, color=(0.65, 0.1, 0.1))
        page.insert_textbox(fitz.Rect(48, 54, 548, 775), content, fontsize=11, fontname="helv")
        page.insert_text((48, 810), "SYNTHETIC TEST DOCUMENT - NO REAL IDENTITY DATA", fontsize=9, color=(0.65, 0.1, 0.1))
        return document.tobytes()


def make_synthetic_png(content: str) -> bytes:
    """Render a clearly watermarked synthetic document as real PNG bytes."""
    try:
        from io import BytesIO
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as exc:
        raise RuntimeError("PNG generation requires the Pillow backend dependency.") from exc

    image = Image.new("RGB", (1275, 1650), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()
    draw.text((60, 35), "SYNTHETIC TEST DOCUMENT - NOT FOR SUBMISSION", fill=(165, 25, 25), font=font)
    draw.text((60, 80), "SYNTHETIC TEST DOCUMENT - NO REAL IDENTITY DATA", fill=(165, 25, 25), font=font)
    y = 150
    for line in content.splitlines():
        for start in range(0, max(len(line), 1), 85):
            draw.text((70, y), line[start:start + 85], fill="black", font=font)
            y += 22
            if y > 1530:
                break
        if y > 1530:
            break
    draw.text((60, 1580), "SYNTHETIC TEST DOCUMENT - NOT FOR SUBMISSION", fill=(165, 25, 25), font=font)
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def make_synthetic_document(document: dict) -> tuple[str, str, bytes]:
    """Return a filename, MIME type and real PDF/PNG payload for one case-bank doc."""
    content = document["content"]
    file_format = str(document.get("format", "pdf")).lower()
    if file_format == "pdf":
        return "synthetic-document.pdf", "application/pdf", make_synthetic_pdf(content)
    if file_format == "png":
        return "synthetic-document.png", "image/png", make_synthetic_png(content)
    raise ValueError("Synthetic documents support only pdf and png formats.")


def get_case_bank(path: Path) -> dict:
    bank = json.loads(path.read_text(encoding="utf-8"))
    if bank.get("synthetic_only") is not True or not bank.get("cases"):
        raise ValueError("The case bank must be non-empty and marked synthetic_only.")
    case_ids = [case.get("id") for case in bank["cases"]]
    if any(not isinstance(case_id, str) or not case_id for case_id in case_ids):
        raise ValueError("Every case-bank scenario must have a non-empty string id.")
    if len(set(case_ids)) != len(case_ids):
        raise ValueError("Case-bank scenario ids must be unique.")
    return bank


def write_jsonl_row(path: Path, row: dict) -> None:
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
        stream.flush()


def write_manifest(path: Path, manifest: dict) -> None:
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    temporary.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_files(paths: list[Path]) -> str:
    digest = hashlib.sha256()
    for path in sorted(paths):
        digest.update(path.name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def rewrite_shuffled_jsonl(path: Path, rows: list[dict]) -> None:
    shuffled = list(rows)
    random.SystemRandom().shuffle(shuffled)
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    with temporary.open("x", encoding="utf-8", newline="\n") as stream:
        for row in shuffled:
            stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    temporary.replace(path)


def report_excerpt(report: dict) -> dict:
    return {
        "knowledge_version": report.get("knowledge_version"),
        "scope": report.get("scope"),
        "profile": {field: item.get("value") for field, item in report.get("profile", {}).items()},
        "questions": report.get("questions", []),
        "requirements": [
            {"label": item.get("label"), "status": item.get("status"),
             "operator": item.get("operator"), "minimum": item.get("minimum"),
             "source_ids": item.get("source_ids", [])}
            for item in report.get("requirements", [])
        ],
        "findings": [
            {"field": item.get("field"), "kind": item.get("kind"), "severity": item.get("severity")}
            for item in report.get("findings", [])
        ],
        "coverage_gaps": report.get("coverage_gaps", []),
    }


def safe_assignment(candidate: object, default_mode: str) -> dict:
    if not isinstance(candidate, dict):
        candidate = {}
    mode = candidate.get("mode")
    if mode not in {"flagsmith", "fixture", "unconfigured"}:
        mode = default_mode
    variant = candidate.get("variant")
    if variant not in {"control", "expert"}:
        variant = None
    return {"mode": mode, "variant": variant, "exposed": candidate.get("exposed") is True}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000/api",
                        help="PatraPilot API root (default: local port 8000).")
    parser.add_argument("--phase", choices=("calibration", "smoke", "final"), default="calibration")
    parser.add_argument("--allow-deterministic", action="store_true",
                        help="Allow deterministic provider only for plumbing/rubric calibration.")
    parser.add_argument("--case-bank", type=Path, default=None,
                        help="Override for calibration/smoke only; final is locked to the held-out bank.")
    parser.add_argument("--run-id", default=None, help="Optional safe run label; otherwise generated.")
    parser.add_argument("--smoke-manifest", type=Path, default=None,
                        help="Verified complete smoke manifest; required for final to pin provider/model configuration.")
    parser.add_argument("--expected-model", default=None,
                        help="Optional assertion of the exact model/version recorded in --smoke-manifest.")
    parser.add_argument("--limit", type=int, default=None,
                        help="Optional case cap for smoke or calibration; final always uses the full held-out bank.")
    parser.add_argument("--output-dir", type=Path, default=REPO_ROOT / "simulations" / "runs",
                        help="Directory for response packets, private assignment map and manifest.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.phase in {"smoke", "final"}:
        env_run_id = os.environ.get("PATRA_EXPERIMENT_RUN_ID", "").strip()
        if not env_run_id:
            phase_label = "live smoke" if args.phase == "smoke" else "final run"
            raise SystemExit(f"The {phase_label} requires PATRA_EXPERIMENT_RUN_ID; set the same value in app and runner environments.")
        if args.run_id and args.run_id != env_run_id:
            raise SystemExit("--run-id must match PATRA_EXPERIMENT_RUN_ID for durable success de-duplication.")
        run_id = env_run_id
    else:
        run_id = args.run_id or datetime.now(timezone.utc).strftime("run-%Y%m%dT%H%M%SZ")
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,80}", run_id):
        raise SystemExit("Run id must use 1–80 letters, digits, dots, underscores, or hyphens.")
    if args.limit is not None and args.limit < 1:
        raise SystemExit("--limit must be a positive number of cases.")
    holdout_bank_path = REPO_ROOT / "simulations" / "case_bank_holdout_v1.json"
    default_bank_path = holdout_bank_path if args.phase == "final" else REPO_ROOT / "simulations" / "case_bank_v1.json"
    case_bank_path = (args.case_bank or default_bank_path).resolve()
    rubric_path = REPO_ROOT / "simulations" / "scoring_rubric_v1.json"
    if args.phase == "final":
        if args.case_bank is not None and case_bank_path != holdout_bank_path.resolve():
            raise SystemExit("The final phase is locked to simulations/case_bank_holdout_v1.json.")
        if case_bank_path != holdout_bank_path.resolve():
            raise SystemExit("The final phase must use simulations/case_bank_holdout_v1.json.")
        if args.limit is not None:
            raise SystemExit("The final phase uses the complete frozen holdout bank; omit --limit.")
        if args.smoke_manifest is None:
            raise SystemExit("The final phase requires --smoke-manifest from the verified live smoke run.")
    bank = get_case_bank(case_bank_path)
    if args.phase == "final" and (
            bank.get("not_used_for_prompt_tuning") is not True or
            not str(bank.get("status", "")).startswith("held_out")):
        raise SystemExit("The final bank must be marked held out and unused for prompt tuning.")
    rubric = json.loads(rubric_path.read_text(encoding="utf-8"))
    if args.phase == "final" and rubric.get("status") != "frozen":
        raise SystemExit("Final traffic requires simulations/scoring_rubric_v1.json to be founder-reviewed and frozen.")
    rubric_version = rubric.get("version")
    if not isinstance(rubric_version, str) or not rubric_version:
        raise SystemExit("The scoring rubric must declare a non-empty version.")
    limit = args.limit if args.limit is not None else (10 if args.phase == "smoke" else None)
    scenarios = bank["cases"][:limit] if limit is not None else bank["cases"]
    if not scenarios:
        raise SystemExit("No cases selected.")

    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    response_path = output_dir / f"{run_id}.responses.jsonl"
    assignment_path = output_dir / f"{run_id}.assignment-map.jsonl"
    manifest_path = output_dir / f"{run_id}.manifest.json"
    for path in (response_path, assignment_path, manifest_path):
        if path.exists():
            raise SystemExit(f"Refusing to overwrite existing run artifact: {path.name}")

    base_url = args.base_url.rstrip("/")
    upload_notice_version = None
    try:
        with httpx.Client(timeout=httpx.Timeout(180, connect=5), trust_env=False) as api:
            health_response = api.get(f"{base_url}/health")
            health_response.raise_for_status()
            health = health_response.json()
            upload_notice_version = health.get("upload_notice_version")
    except httpx.HTTPError:
        raise SystemExit("PatraPilot API health check failed; no cases were sent.") from None

    provider_mode = health.get("provider_mode", "unknown")
    experiment_mode = health.get("experiment_mode", "unknown")
    if provider_mode == "deterministic" and not args.allow_deterministic:
        raise SystemExit("Deterministic provider is allowed only with --allow-deterministic for development calibration.")
    if args.phase == "calibration" and experiment_mode == "flagsmith":
        raise SystemExit("Calibration is blocked in a live Flagsmith environment; use fixture/unconfigured mode or a separate smoke environment.")
    if args.phase in {"smoke", "final"}:
        if provider_mode not in {"gemini", "ollama", "orcarouter"}:
            raise SystemExit("A live Flagsmith smoke/final run requires the live consultation provider, not deterministic mode.")
        if experiment_mode != "flagsmith":
            raise SystemExit("A live Flagsmith smoke/final run requires an active Flagsmith client.")
        if os.environ.get("PATRA_EXPERIMENT_MODE", "").strip().lower() != "flagsmith":
            raise SystemExit("The runner environment must explicitly select PATRA_EXPERIMENT_MODE=flagsmith.")
        if not os.environ.get("FLAGSMITH_ENVIRONMENT_KEY", "").strip():
            raise SystemExit("The runner environment needs FLAGSMITH_ENVIRONMENT_KEY; no value is printed.")
        if not os.environ.get("PATRA_EXPERIMENT_LEDGER_PATH", "").strip():
            raise SystemExit("A live Flagsmith smoke/final run requires PATRA_EXPERIMENT_LEDGER_PATH for durable success tracking.")
    if not isinstance(upload_notice_version, str) or not upload_notice_version:
        raise SystemExit("The API does not publish the current upload notice version required for file processing.")
    expected_model = None
    backend_source_hash = sha256_files(list((REPO_ROOT / "backend" / "app").glob("*.py")))
    if args.phase == "final":
        try:
            smoke_manifest = json.loads(args.smoke_manifest.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raise SystemExit("The verified smoke manifest is missing or invalid JSON.") from None
        if not isinstance(smoke_manifest, dict):
            raise SystemExit("The verified smoke manifest must be a JSON object.")
        if (smoke_manifest.get("phase") != "smoke" or
                smoke_manifest.get("status") != "complete" or
                smoke_manifest.get("run_id") == run_id or
                smoke_manifest.get("experiment_mode") != "flagsmith" or
                smoke_manifest.get("provider_mode") != provider_mode or
                smoke_manifest.get("model_configuration_valid") is not True or
                not isinstance(smoke_manifest.get("exposed_sessions"), int) or
                smoke_manifest.get("exposed_sessions") < 1 or
                set(smoke_manifest.get("exposed_sessions_by_arm", {})) != {"control", "expert"}):
            raise SystemExit("The smoke manifest must confirm a completed, separate live run with both variants exposed.")
        if smoke_manifest.get("backend_source_sha256") != backend_source_hash:
            raise SystemExit("Backend source changed after smoke; rerun and verify smoke with the frozen code.")
        smoke_pairs = smoke_manifest.get("provider_model_pairs", [])
        if (not isinstance(smoke_pairs, list) or len(smoke_pairs) != 1 or
                not isinstance(smoke_pairs[0], dict) or
                smoke_pairs[0].get("provider_mode") != provider_mode or
                not isinstance(smoke_pairs[0].get("model"), str) or not smoke_pairs[0]["model"]):
            raise SystemExit("The smoke manifest must record exactly one provider model/version.")
        expected_model = smoke_pairs[0]["model"]
        if args.expected_model and args.expected_model != expected_model:
            raise SystemExit("--expected-model does not match the verified smoke manifest.")
    if args.phase == "final":
        guidance_path = REPO_ROOT / "knowledge" / "founder_guidance.json"
        guidance = json.loads(guidance_path.read_text(encoding="utf-8")) if guidance_path.exists() else []
        if not any(item.get("approved") is True for item in guidance):
            raise SystemExit("No founder-approved treatment is present; the final experiment is not ready.")

    responses: list[dict] = []
    assignment_rows: list[dict] = []
    provider_model_observations: set[tuple[object, object]] = set()
    session_started = utc_now()
    api_errors = 0
    interrupted = False

    response_path.open("x", encoding="utf-8", newline="\n").close()
    assignment_path.open("x", encoding="utf-8", newline="\n").close()

    def progress_manifest(status: str) -> dict:
        exposed_by_arm = Counter(row["arm"] for row in assignment_rows if row["arm"])
        invalid_by_arm = Counter(row["arm"] for row in assignment_rows
                                 if not row["valid_session"] and row["arm"])
        provider_models = sorted(provider_model_observations,
                                 key=lambda item: (str(item[0]), str(item[1])))
        model_consistent = None
        if args.phase in {"smoke", "final"} and responses:
            model_consistent = (
                len(provider_models) == 1 and
                provider_models[0][0] == provider_mode and
                isinstance(provider_models[0][1], str) and
                (expected_model is None or provider_models[0][1] == expected_model)
            )
        manifest = {
            "run_id": run_id,
            "phase": args.phase,
            "status": status,
            "started_at": session_started,
            "synthetic_only": True,
            "provider_mode": provider_mode,
            "experiment_mode": experiment_mode,
            "case_bank_file": case_bank_path.name,
            "case_bank_version": bank.get("version"),
            "case_bank_sha256": sha256_file(case_bank_path),
            "rubric_version": rubric_version,
            "rubric_status": rubric.get("status"),
            "rubric_sha256": sha256_file(rubric_path),
            "backend_source_sha256": backend_source_hash,
            "expected_model": expected_model,
            "provider_model_pairs": [
                {"provider_mode": mode, "model": model} for mode, model in provider_models
            ],
            "model_configuration_valid": model_consistent,
            "knowledge_version": health.get("knowledge_version"),
            "selected_cases": len(scenarios),
            "completed_cases": len(responses),
            "unprocessed_sessions": len(scenarios) - len(responses),
            "valid_sessions": sum(row["valid_session"] for row in responses),
            "exposed_sessions": sum(row["exposed"] for row in assignment_rows),
            "eligible_sessions": sum(row["experiment_eligible"] for row in assignment_rows),
            "invalid_sessions": sum(not row["valid_session"] for row in assignment_rows),
            "invalid_sessions_by_arm": dict(invalid_by_arm),
            "invalid_sessions_without_exposed_arm": sum(
                not row["valid_session"] and row["arm"] is None for row in assignment_rows
            ),
            "exposed_sessions_by_arm": dict(exposed_by_arm),
            "api_errors": api_errors,
            "interrupted": interrupted,
            "scores_recorded": False,
            "flagsmith_success_events_emitted": False,
        }
        if status != "running":
            manifest["finished_at"] = utc_now()
        return manifest

    write_manifest(manifest_path, progress_manifest("running"))

    with httpx.Client(timeout=httpx.Timeout(180, connect=5), trust_env=False) as api:
        for scenario in scenarios:
            packet_id = uuid4().hex
            case_id = None
            token = None
            answer_rows: list[dict] = []
            turn_metrics: list[dict] = []
            report = {}
            assignment = {"mode": experiment_mode, "variant": None, "exposed": False}
            valid = False
            invalid_reason = None
            try:
                created = api.post(f"{base_url}/cases", json={
                    "fields": scenario.get("initial_fields", {}),
                    "synthetic": True,
                    "enroll_experiment": args.phase in {"smoke", "final"},
                })
                created.raise_for_status()
                case_data = created.json()
                case_id = case_data["id"]
                token = case_data["token"]
                headers = {"Authorization": f"Bearer {token}"}

                for document_index, document in enumerate(scenario.get("documents", []), start=1):
                    filename, mime_type, document_bytes = make_synthetic_document(document)
                    uploaded = api.post(
                        f"{base_url}/cases/{case_id}/documents",
                        headers=headers,
                        data={"document_type": document["type"], "upload_notice_acknowledged": "true",
                              "upload_notice_version": upload_notice_version},
                        files={"file": (f"synthetic-{document_index}-{filename}", document_bytes, mime_type)},
                    )
                    uploaded.raise_for_status()
                    document_id = uploaded.json()["id"]
                    corrections = document.get("corrections")
                    if corrections:
                        corrected = api.patch(
                            f"{base_url}/cases/{case_id}/documents/{document_id}",
                            headers=headers,
                            json={"fields": corrections},
                        )
                        corrected.raise_for_status()

                report_response = api.get(f"{base_url}/cases/{case_id}/report", headers=headers)
                report_response.raise_for_status()
                report = report_response.json()
                prompts = [bank["shared_question"], *scenario.get("followups", [])]
                for prompt in prompts:
                    chat_response = api.post(
                        f"{base_url}/cases/{case_id}/chat",
                        headers=headers,
                        json={"message": prompt},
                    )
                    chat_response.raise_for_status()
                    answer = chat_response.json()
                    provider_model_observations.add((answer.get("mode"), answer.get("model")))
                    if isinstance(answer.get("usage"), dict):
                        turn_metrics.append(answer["usage"])
                    if len(answer_rows) == 0:
                        candidate = answer.get("experiment") or {}
                        assignment = safe_assignment(candidate, experiment_mode)
                    answer_rows.append({
                        "question": prompt,
                        "answer": answer.get("answer"),
                        "source_ids": answer.get("source_ids", []),
                        "sources": answer.get("sources", []),
                    })
                valid = bool(answer_rows and answer_rows[-1].get("answer"))
                if not valid:
                    invalid_reason = "empty_consultation_response"
            except httpx.HTTPStatusError as exc:
                api_errors += 1
                invalid_reason = f"http_{exc.response.status_code}"
            except (httpx.RequestError, KeyError, ValueError, RuntimeError) as exc:
                api_errors += 1
                invalid_reason = f"runner_or_transport_error_{type(exc).__name__}"
            except KeyboardInterrupt:
                interrupted = True
                invalid_reason = "runner_interrupted"
            finally:
                if case_id and token:
                    headers = {"Authorization": f"Bearer {token}"}
                    try:
                        # The API persists exposure before calling the provider.
                        # Recover that assignment when the first chat returned an error.
                        observed = api.get(f"{base_url}/cases/{case_id}", headers=headers)
                        if observed.is_success:
                            saved = observed.json().get("experiment")
                            if saved:
                                assignment = safe_assignment(saved, experiment_mode)
                    except (httpx.HTTPError, ValueError):
                        pass
                    try:
                        api.delete(f"{base_url}/cases/{case_id}", headers=headers)
                    except httpx.HTTPError:
                        pass

            exposed = assignment.get("mode") == "flagsmith" and assignment.get("exposed") is True
            arm = assignment.get("variant") if exposed else None
            assignment_recorded = assignment.get("variant") in {"control", "expert"}
            if exposed:
                assignment_state = "exposed"
            elif assignment_recorded and assignment.get("mode") == "flagsmith":
                assignment_state = "flagsmith_unexposed"
            elif assignment.get("mode") == "fixture":
                assignment_state = "fixture_only"
            elif assignment.get("mode") == "flagsmith":
                assignment_state = "not_assigned"
            else:
                assignment_state = "not_randomized"
            response_row = {
                "packet_id": packet_id,
                "synthetic": True,
                "valid_session": valid,
                "invalid_reason": invalid_reason,
                "report": report_excerpt(report) if report else None,
                "turns": answer_rows,
                "independent_score": None,
                "case_evaluation_passed": None,
                "score_status": "not_scored",
            }
            assignment_row = {
                "packet_id": packet_id,
                "run_id": run_id,
                "scenario_id": scenario["id"],
                "case_id": case_id,
                "synthetic": True,
                "phase": args.phase,
                "assignment": assignment,
                "assignment_recorded": assignment_recorded,
                "assignment_state": assignment_state,
                "arm": arm,
                "exposed": exposed,
                "valid_session": valid,
                "invalid_reason": invalid_reason,
                "experiment_eligible": valid and exposed,
                "turn_metrics": turn_metrics,
            }
            responses.append(response_row)
            assignment_rows.append(assignment_row)
            write_jsonl_row(response_path, response_row)
            write_jsonl_row(assignment_path, assignment_row)
            write_manifest(manifest_path, progress_manifest("running"))
            if interrupted:
                break

    # The scorer must not infer treatment order from a response row's position.
    # Packet IDs remain unchanged so locked scores still join to the private map.
    rewrite_shuffled_jsonl(response_path, responses)
    provider_models = provider_model_observations
    protocol_deviation_reasons = []
    if args.phase in {"smoke", "final"}:
        if not provider_models:
            protocol_deviation_reasons.append("no_provider_model_observed")
        elif len(provider_models) != 1:
            protocol_deviation_reasons.append("provider_model_changed_during_run")
        else:
            observed_mode, observed_model = next(iter(provider_models))
            if observed_mode != provider_mode:
                protocol_deviation_reasons.append("provider_mode_mismatch")
            if expected_model and observed_model != expected_model:
                protocol_deviation_reasons.append("expected_model_mismatch")
        if args.phase == "smoke":
            exposed_arms = {row["arm"] for row in assignment_rows if row["exposed"] and row["arm"]}
            if exposed_arms != {"control", "expert"}:
                protocol_deviation_reasons.append("smoke_did_not_observe_both_variants")
            if any(row.get("valid_session") is not True for row in responses):
                protocol_deviation_reasons.append("smoke_contains_invalid_sessions")
    final_status = "interrupted" if interrupted else (
        "protocol_deviation" if protocol_deviation_reasons else "complete"
    )
    manifest = progress_manifest(final_status)
    manifest["protocol_deviation_reasons"] = protocol_deviation_reasons
    manifest["assignment_map_sha256"] = sha256_file(assignment_path)
    manifest["blind_response_packet_sha256"] = sha256_file(response_path)
    write_manifest(manifest_path, manifest)
    print(f"Collected {len(responses)} synthetic {args.phase} sessions; valid={manifest['valid_sessions']}, exposed={manifest['exposed_sessions']}, scored=0, status={manifest['status']}.")
    print(f"Blind packets: {response_path}")
    print(f"Private assignment map: {assignment_path}")
    print(f"Run manifest: {manifest_path}")
    return 130 if interrupted else 0


if __name__ == "__main__":
    raise SystemExit(main())
