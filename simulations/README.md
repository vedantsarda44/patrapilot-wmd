# Synthetic experiment preparation

These banks are synthetic-only and contain expected rubric anchors, not scores or outcomes:

- `case_bank_v1.json` version 1.3 has 31 calibration scenarios. Normal fresh-adult cases now state citizenship by birth when that fact is known, with a separate partial case for an unknown citizenship basis. Changed-address reissue cases assess current-address proof without treating the expected old-passport difference as a finding; contradictory current-address proof uses the `address_difference` finding kind.
- `case_bank_holdout_v1.json` has 10 separate held-out scenarios. The final runner is locked to this complete bank; do not use it to tune prompts or the rubric.

The API runner generates valid watermarked PDF and PNG bytes in memory from synthetic text. It never creates realistic identity cards or real document numbers. Every generated API case is explicitly marked `synthetic=true`. Calibration cases set `enroll_experiment=false`. Only the live `smoke` and `final` phases request enrollment, after API health confirms a live provider and Flagsmith client and the runner confirms explicit live configuration.

The runner writes blind response packets separately from a private assignment map. At completion it shuffles the response packet while preserving `packet_id` joins. The map includes the sanitized assignment, exposed arm, invalid-session status and reason, and whether an assignment was recorded; it never stores a case token. If a first chat fails after assignment, the runner reads the persisted sanitized case metadata before deleting the temporary case. Invalid exposures remain attributable to their arm in the manifest. Do not give or publish the private map with blind scoring packets.

To check the local official Passport Seva PDFs for accidental applicant-field extraction, run `python simulations/audit_official_reference_artifacts.py --output simulations/official_reference_pdf_probe_2026-12-06.json`. The probe records filenames, hashes, inferred types, field names and safe rejection reasons; it never records field values. It is a parser-safety check, not an applicant-document accuracy measure.

## Collect a keyless calibration packet

From the PatraPilot repository root, start the backend with the deterministic or local provider. Then run:

```powershell
..\..\work\patra-venv\Scripts\python.exe simulations\run_api_calibration.py --phase calibration --allow-deterministic
```

`--allow-deterministic` is only for API plumbing and rubric calibration. It does not validate a live model treatment or emit Flagsmith events. The script refuses calibration traffic against a live Flagsmith environment.

For an Ollama or hosted synthetic-only provider, start the backend with that provider and omit `--allow-deterministic`. The script records the actual provider mode and model returned by the API. It does not score responses.

Install the event-capable Flagsmith SDK for live mode with `pip install -r requirements-experiment.txt`. The default app requirements keep live experimentation optional and unconfigured.

Artifacts default to `simulations/runs/`; `--output-dir` can point to an isolated location:

- `*.responses.jsonl` contains shuffled blind packets with structured report excerpts and actual answers; packet IDs are the score-join keys.
- `*.assignment-map.jsonl` contains private case UUIDs, assignment metadata, and arm attribution.
- `*.manifest.json` contains run settings and valid, exposed, eligible, and invalid-session counts, including invalid counts by arm.

The runner flushes both JSONL rows and refreshes the manifest after every completed case. The manifest status remains `running` if the process exits unexpectedly, and records `interrupted` plus unprocessed count when stopped with Ctrl+C; do not treat an incomplete run as a complete sample. It records hashes for the selected bank, rubric, response packet and assignment map, plus observed provider/model versions. A final model mismatch sets `protocol_deviation`.

Use temporary `PATRA_DB` and `--output-dir` paths for local smoke checks so test cases and outputs stay isolated.

## Live smoke and final phases

Use `--phase smoke` only with a dedicated connected Flagsmith smoke environment, an explicitly selected provider accepted by the runner (Gemini, Ollama, or OrcaRouter), `PATRA_EXPERIMENT_MODE=flagsmith`, an environment key, a durable ledger path, and a unique explicit run ID shared by app and runner. It uses ten synthetic calibration cases by default, may send real exposure events, and never creates conversions. A smoke manifest is accepted for final preflight only if both variants were exposed, every selected session was valid, and one stable model was observed. Use a separate clean environment/experiment for final; smoke exposures without conversions would otherwise be included in the same experiment's results. Check assignment and event receipt in the connected smoke warehouse before starting a final run. Keep identities and artifacts separate.

`--phase final` requires a matching `PATRA_EXPERIMENT_RUN_ID`, a durable `PATRA_EXPERIMENT_LEDGER_PATH`, a live Flagsmith app, a Gemini, Ollama, or OrcaRouter provider, a verified `--smoke-manifest`, and at least one approved founder-guidance entry. It reads the exact smoke model from that manifest and rejects final traffic if backend source changed. It also rejects `--limit`, bank overrides, and the current rubric until the rubric status is `frozen`. It uses all 10 held-out cases. That bank cannot support a scenario-diverse 40–100-session target without adding and freezing more unseen cases.

After blind scoring, only exposed live Flagsmith cases that pass the frozen independent rubric may emit the primary conversion. The `record_independent_successes.py` runner refuses fixture assignments and non-final or incomplete runs. It requires a score row for every packet, dimension totals and evidence notes, and an explicit invalid-session reason. Run without `--emit` first; use `--emit` only after reviewing the locked scores and private assignment map. It flushes and closes the SDK but records queue/flush attempts, not proof of warehouse delivery. Verify event counts in Flagsmith.

## Current status after the hackathon

The Flagsmith project, `consultant_intelligence_variant` flag, and `case_evaluation_passed` metric were provisioned during the hackathon, but the experiment was never launched. There is no live assignment, exposure, success event, warehouse result, or A/B finding to report. The current local app is unconfigured for Flagsmith; experiment-mode variables and an event ledger are absent. Treat the setup and provider checks above as historical protocol evidence, not a ready experiment.

The three draft Expert treatment entries in `docs/founder_calibration.md` remain unapproved. Founder-provided experience may be shown as clearly optional guidance in the product only where it is represented in the approved guidance registry; it does not alter the official checklist. Do not start an experiment until the treatment text is explicitly approved, the scoring rubric and critical-error rules are frozen, the core product has passed acceptance, and assignment/event delivery is verified in the selected Flagsmith warehouse. No real applicant documents may enter experiment traffic.

Historical synthetic provider checks and deterministic calibration runs are documented above. They do not measure answer quality, passport-office outcomes, user satisfaction, or treatment impact. The prior OrcaRouter credential was pasted in chat and must be rotated before any future provider use.

## Deterministic rule-combination matrix

Run the registry-level matrix from the repository root:

```powershell
.\.venv\Scripts\python.exe simulations\rule_matrix_runner.py --count 10000 --seed 20261206 --output simulations\rule_matrix_report_2026-12-06-non-ecr-expanded.json
```

The current 6 December 2026 report (schema 1.7; requirements snapshot 2026-12-06.3 and coverage snapshot 2026-12-06.4) evaluates 10,000 distinct synthetic input profiles and 10,000 distinct rule profiles (excluding identity). It checks source-citation integrity, selected minor/adoption boundaries, Tatkaal screens, name-change and reissue routes, and the Non-ECR age, education, diploma, nursing, professional-degree, Permanent Immigration Visa, overseas-stay, and seaman-with-CDC groups. It deliberately allocates 3,000 profiles to adult Fresh Non-ECR route combinations and varies DOBs across calendar dates. The run emitted 62 age, 170 education, 185 diploma, 194 nursing, 180 professional-degree, 192 immigration-visa, 174 overseas-stay, and 159 CDC evidence groups; all selected invariants passed. The report is `rule_matrix_report_2026-12-06-non-ecr-expanded.json` (seed 20261206, zero selected invariant failures). The scenario date is 2026-12-05 and is separate from report generation. This evaluates deterministic report combinations only: it does not submit documents, exercise OCR, score consultation quality, establish passport-office acceptance, or measure real-world accuracy. See the JSON report for scope counts and limitations.
