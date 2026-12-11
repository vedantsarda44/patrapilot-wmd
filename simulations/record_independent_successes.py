"""Optionally emit independent rubric passes as Flagsmith conversions.

The default is a keyless dry run. Remote events require the explicit --emit
flag, a frozen score file, a final-run assignment map, and live SDK settings.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "backend"))

try:
    from backend.app.experiments import ExperimentClient, ExperimentDegradedError, ExperimentFatalError
except ModuleNotFoundError:
    from app.experiments import ExperimentClient, ExperimentDegradedError, ExperimentFatalError


def read_jsonl(path: Path) -> list[dict]:
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path.name}:{line_number} is not valid JSONL.") from exc
        if not isinstance(row, dict):
            raise ValueError(f"{path.name}:{line_number} must be a JSON object.")
        rows.append(row)
    return rows


def read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not read valid JSON from {path.name}.") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{path.name} must contain a JSON object.")
    return value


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


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assignment-map", type=Path, required=True,
                        help="Private assignment map produced by run_api_calibration.py.")
    parser.add_argument("--manifest", type=Path, default=None,
                        help="Completed run manifest; defaults to <run-id>.manifest.json beside the assignment map.")
    parser.add_argument("--scores", type=Path, required=True,
                        help="Locked independent scores keyed by packet_id; do not include raw applicant data.")
    parser.add_argument("--rubric-version", required=True,
                        help="The exact rubric version frozen before this run.")
    parser.add_argument("--pass-threshold", type=int, default=None,
                        help="Optional assertion of the frozen rubric threshold; must match the rubric and score file.")
    parser.add_argument("--emit", action="store_true",
                        help="Send eligible primary events to Flagsmith; without this, the script is keyless.")
    parser.add_argument("--output", type=Path, default=None,
                        help="Telemetry receipt JSONL path; default is simulations/runs/<run-id>.telemetry.jsonl.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.pass_threshold is not None and (args.pass_threshold < 0 or args.pass_threshold > 100):
        raise SystemExit("Pass threshold must be between 0 and 100.")
    assignment_rows = read_jsonl(args.assignment_map)
    score_rows = read_jsonl(args.scores)
    if not assignment_rows:
        raise SystemExit("Assignment map is empty.")

    run_ids = {row.get("run_id") for row in assignment_rows}
    phases = {row.get("phase") for row in assignment_rows}
    if len(run_ids) != 1 or None in run_ids:
        raise SystemExit("Assignment map must contain one non-empty run_id.")
    run_id = next(iter(run_ids))
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,80}", str(run_id)):
        raise SystemExit("Assignment map has an invalid run_id.")
    if phases != {"final"}:
        raise SystemExit("Only a final randomized run may emit Flagsmith success events.")
    if len({row.get("packet_id") for row in assignment_rows}) != len(assignment_rows):
        raise SystemExit("Assignment map contains duplicate packet IDs.")
    assignments = {row["packet_id"]: row for row in assignment_rows}

    # Preserve a safe receipt for fixture-only input without requiring live-run
    # artifacts. This path cannot construct a Flagsmith client or emit events.
    if args.emit and all((row.get("assignment") or {}).get("mode") == "fixture"
                         for row in assignment_rows):
        if len({row.get("packet_id") for row in score_rows}) != len(score_rows):
            raise SystemExit("Score file has a missing or repeated packet_id.")
        if any(row.get("packet_id") not in assignments for row in score_rows):
            raise SystemExit("Score file contains a packet_id absent from the assignment map.")
        if {row.get("packet_id") for row in score_rows} != set(assignments):
            raise SystemExit("The score file must account for every fixture packet.")
        output = args.output or (REPO_ROOT / "simulations" / "runs" / f"{run_id}.telemetry.jsonl")
        if output.exists():
            raise SystemExit(f"Refusing to overwrite existing telemetry receipt: {output.name}")
        receipts = [
            {"packet_id": row["packet_id"],
             "status": "pass_not_eligible_no_live_exposure"
             if row.get("case_evaluation_passed") is True else "scored_failure_no_conversion",
             "queued_to_sdk": False}
            for row in score_rows
        ]
        write_jsonl(output, receipts)
        print("Fixture assignments cannot emit Flagsmith events; wrote a no-exposure safety receipt.")
        return 0

    manifest_path = args.manifest or args.assignment_map.with_name(f"{run_id}.manifest.json")
    if not manifest_path.is_file():
        raise SystemExit("The completed final-run manifest is required before scoring or telemetry.")
    try:
        manifest = read_json(manifest_path)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    if (manifest.get("run_id") != run_id or manifest.get("phase") != "final" or
            manifest.get("status") != "complete" or manifest.get("synthetic_only") is not True):
        raise SystemExit("The manifest must identify this completed synthetic final run.")
    if (manifest.get("case_bank_file") != "case_bank_holdout_v1.json" or
            manifest.get("unprocessed_sessions") != 0 or
            manifest.get("selected_cases") != len(assignments) or
            manifest.get("completed_cases") != len(assignments)):
        raise SystemExit("The final manifest does not confirm the complete frozen holdout bank.")
    holdout_path = REPO_ROOT / "simulations" / "case_bank_holdout_v1.json"
    if manifest.get("case_bank_sha256") != sha256_file(holdout_path):
        raise SystemExit("The held-out case bank changed after the final run.")
    backend_source_hash = sha256_files(list((REPO_ROOT / "backend" / "app").glob("*.py")))
    if manifest.get("backend_source_sha256") != backend_source_hash:
        raise SystemExit("Backend source changed after the final run.")
    if manifest.get("assignment_map_sha256") != sha256_file(args.assignment_map):
        raise SystemExit("The assignment map hash does not match the completed run manifest.")
    response_path = args.assignment_map.with_name(f"{run_id}.responses.jsonl")
    if not response_path.is_file() or manifest.get("blind_response_packet_sha256") != sha256_file(response_path):
        raise SystemExit("The blind response packet is missing or does not match the completed run manifest.")
    try:
        response_rows = read_jsonl(response_path)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    if ({row.get("packet_id") for row in response_rows} != set(assignments) or
            len(response_rows) != len(assignments)):
        raise SystemExit("The blind response packet and private assignment map do not join one-to-one.")
    response_private_fields = {
        "arm", "assignment", "run_id", "phase", "experiment", "case_id",
        "scenario_id", "stratum", "expected_anchors", "provider_mode", "model", "usage",
    }
    if any(response_private_fields & set(row) for row in response_rows):
        raise SystemExit("The blind response packet contains assignment, case-bank or run metadata.")
    if any(response_private_fields & set(turn)
           for row in response_rows for turn in row.get("turns", []) if isinstance(turn, dict)):
        raise SystemExit("A blind response turn contains provider or run metadata.")
    if manifest.get("model_configuration_valid") is not True:
        raise SystemExit("The final manifest does not confirm one stable provider model matching the frozen smoke model.")
    if manifest.get("exposed_sessions") != sum(row.get("exposed") is True for row in assignment_rows):
        raise SystemExit("The assignment map exposure count does not match the manifest.")
    if manifest.get("invalid_sessions") != sum(row.get("valid_session") is False for row in assignment_rows):
        raise SystemExit("The assignment map invalid-session count does not match the manifest.")
    if any(row.get("phase") != "final" or row.get("synthetic") is not True or
           not isinstance(row.get("valid_session"), bool) or
           not isinstance(row.get("exposed"), bool) for row in assignment_rows):
        raise SystemExit("Every assignment row must be a synthetic final session with explicit validity and exposure state.")

    rubric_path = REPO_ROOT / "simulations" / "scoring_rubric_v1.json"
    try:
        rubric = read_json(rubric_path)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    if rubric.get("status") != "frozen":
        raise SystemExit("The rubric must be founder-reviewed and frozen before scoring or telemetry.")
    if (manifest.get("rubric_status") != "frozen" or
            manifest.get("rubric_sha256") != sha256_file(rubric_path)):
        raise SystemExit("The frozen rubric changed after the final run or does not match its manifest.")
    rubric_version = rubric.get("version")
    if not isinstance(rubric_version, str) or not rubric_version:
        raise SystemExit("The frozen rubric must declare a non-empty version.")
    if args.rubric_version != rubric_version or manifest.get("rubric_version") != rubric_version:
        raise SystemExit("The rubric version must match the frozen rubric and final manifest.")
    threshold = rubric.get("primary_threshold")
    if not isinstance(threshold, int) or isinstance(threshold, bool) or not 0 <= threshold <= 100:
        raise SystemExit("The frozen rubric must declare a threshold from 0 to 100.")
    if args.pass_threshold is not None and args.pass_threshold != threshold:
        raise SystemExit("--pass-threshold does not match the frozen rubric.")
    if rubric.get("pass_requires_no_critical_error") is not True:
        raise SystemExit("The frozen rubric must require no critical error for a primary pass.")
    dimension_rows = rubric.get("dimensions")
    if not isinstance(dimension_rows, list) or not dimension_rows:
        raise SystemExit("The frozen rubric must define scoring dimensions.")
    dimension_limits = {}
    for dimension in dimension_rows:
        dimension_id = dimension.get("id") if isinstance(dimension, dict) else None
        max_points = dimension.get("max_points") if isinstance(dimension, dict) else None
        if (not isinstance(dimension_id, str) or not dimension_id or dimension_id in dimension_limits or
                not isinstance(max_points, (int, float)) or isinstance(max_points, bool) or max_points < 0):
            raise SystemExit("The frozen rubric has invalid or repeated scoring dimensions.")
        dimension_limits[dimension_id] = max_points

    score_by_packet = {}
    for row in score_rows:
        packet_id = row.get("packet_id")
        if not packet_id or packet_id in score_by_packet:
            raise SystemExit("Score file has a missing or repeated packet_id.")
        if packet_id not in assignments:
            raise SystemExit("Score file contains a packet_id absent from the assignment map.")
        if row.get("rubric_version") != rubric_version:
            raise SystemExit("Score file rubric_version does not match --rubric-version.")
        if row.get("pass_threshold") != threshold:
            raise SystemExit("Score file pass_threshold does not match --pass-threshold.")
        mapped = assignments[packet_id]
        score_status = row.get("score_status")
        if score_status == "not_scored_invalid_session":
            if (mapped.get("valid_session") is not False or
                    row.get("case_evaluation_passed") is not False or
                    row.get("invalid_reason") != mapped.get("invalid_reason")):
                raise SystemExit("Only an invalid session may be explicitly marked not scored, with its recorded reason.")
            score_by_packet[packet_id] = row
            continue
        if score_status != "scored" or mapped.get("valid_session") is not True:
            raise SystemExit("Every valid session must be scored; every invalid session must carry an explicit not-scored status.")
        score = row.get("score")
        critical = row.get("critical_error")
        passed = row.get("case_evaluation_passed")
        if not isinstance(score, (int, float)) or isinstance(score, bool) or not 0 <= score <= 100:
            raise SystemExit("Every score must be a numeric value from 0 to 100.")
        if not isinstance(critical, bool) or not isinstance(passed, bool):
            raise SystemExit("critical_error and case_evaluation_passed must be booleans.")
        dimension_scores = row.get("dimension_scores")
        dimension_reasons = row.get("dimension_reasons")
        if not isinstance(dimension_scores, dict) or set(dimension_scores) != set(dimension_limits):
            raise SystemExit("dimension_scores must include exactly the frozen rubric dimensions.")
        if not isinstance(dimension_reasons, dict) or set(dimension_reasons) != set(dimension_limits):
            raise SystemExit("dimension_reasons must include an evidence note for each frozen rubric dimension.")
        dimension_total = 0.0
        for dimension_id, max_points in dimension_limits.items():
            value = dimension_scores.get(dimension_id)
            reason = dimension_reasons.get(dimension_id)
            if (not isinstance(value, (int, float)) or isinstance(value, bool) or
                    not 0 <= value <= max_points):
                raise SystemExit("Every dimension score must be numeric and within its frozen maximum.")
            if not isinstance(reason, str) or not reason.strip():
                raise SystemExit("Every dimension score requires a short evidence-based reason.")
            dimension_total += value
        if not math.isclose(float(score), dimension_total, abs_tol=0.001):
            raise SystemExit("The total score must equal the sum of frozen dimension scores.")
        critical_reason = row.get("critical_error_reason")
        if critical and (not isinstance(critical_reason, str) or not critical_reason.strip()):
            raise SystemExit("A critical error requires a recorded reason.")
        if passed != (score >= threshold and not critical):
            raise SystemExit("A score row conflicts with the frozen pass threshold or critical-error rule.")
        score_by_packet[packet_id] = row

    if set(score_by_packet) != set(assignments):
        missing = len(set(assignments) - set(score_by_packet))
        raise SystemExit(f"The score file must account for every final packet; {missing} packet(s) are missing.")

    eligible: list[tuple[dict, dict]] = []
    receipts: list[dict] = []
    for packet_id, score in score_by_packet.items():
        mapped = assignments[packet_id]
        assignment = mapped.get("assignment") or {}
        if score.get("score_status") == "not_scored_invalid_session":
            receipts.append({"packet_id": packet_id, "status": "invalid_session_not_scored_no_conversion",
                             "invalid_reason": mapped.get("invalid_reason")})
            continue
        if not score["case_evaluation_passed"]:
            receipts.append({"packet_id": packet_id, "status": "scored_failure_no_conversion"})
            continue
        if (not mapped.get("valid_session") or not mapped.get("exposed") or
                assignment.get("mode") != "flagsmith" or
                assignment.get("variant") not in {"control", "expert"} or
                mapped.get("case_id") is None):
            receipts.append({"packet_id": packet_id, "status": "pass_not_eligible_no_live_exposure"})
            continue
        eligible.append((mapped, score))

    output = args.output or (REPO_ROOT / "simulations" / "runs" / f"{run_id}.telemetry.jsonl")
    if output.exists():
        raise SystemExit(f"Refusing to overwrite existing telemetry receipt: {output.name}")

    if args.emit and eligible:
        if os.environ.get("PATRA_EXPERIMENT_MODE") != "flagsmith":
            raise SystemExit("--emit requires PATRA_EXPERIMENT_MODE=flagsmith.")
        if os.environ.get("PATRA_EXPERIMENT_RUN_ID") != run_id:
            raise SystemExit("PATRA_EXPERIMENT_RUN_ID must match the final run id in the assignment map.")
        try:
            client = ExperimentClient.from_env()
        except ExperimentFatalError as exc:
            raise SystemExit(f"Flagsmith client configuration is fatal: {exc.code}.") from None
        if client.mode != "flagsmith":
            raise SystemExit("--emit requires an active Flagsmith SDK client.")
        queued = 0
        client_error = None
        try:
            for mapped, _score in eligible:
                try:
                    result = client.record_success(
                        mapped["case_id"], assignment=mapped.get("assignment")
                    )
                    receipts.append({"packet_id": mapped["packet_id"], "status": result.status,
                                     "queued_to_sdk": result.queued_to_sdk})
                    queued += int(result.queued_to_sdk)
                except ExperimentDegradedError as exc:
                    client_error = exc.code
                    receipts.append({"packet_id": mapped["packet_id"], "status": exc.code,
                                     "queued_to_sdk": False})
                    break
            try:
                client.flush_events()
            except ExperimentDegradedError as exc:
                client_error = client_error or exc.code
        finally:
            try:
                client.close()
            except ExperimentDegradedError as exc:
                client_error = client_error or exc.code
        if client_error:
            receipts.append({"status": "run_degraded", "error_code": client_error,
                             "queued_count_before_degradation": queued})
    else:
        receipts.extend({"packet_id": mapped["packet_id"],
                         "status": "dry_run_eligible_success",
                         "queued_to_sdk": False}
                        for mapped, _score in eligible)

    write_jsonl(output, receipts)
    scored_count = sum(row.get("score_status") == "scored" for row in score_by_packet.values())
    invalid_count = len(score_by_packet) - scored_count
    print(f"Packets accounted: {len(score_by_packet)}; scored={scored_count}; invalid not scored={invalid_count}; eligible passes={len(eligible)}; emit requested={args.emit}.")
    print(f"Telemetry receipt: {output.relative_to(REPO_ROOT) if output.is_relative_to(REPO_ROOT) else output}")
    if args.emit and eligible:
        print("Receipt records SDK queue/flush attempts; verify event and exposure counts in Flagsmith before reporting results.")
    elif args.emit:
        print("No eligible live exposed successes; no Flagsmith conversion was sent.")
    return 2 if any(row.get("status") == "run_degraded" for row in receipts) else 0


if __name__ == "__main__":
    raise SystemExit(main())
