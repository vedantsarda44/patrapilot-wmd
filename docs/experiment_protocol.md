# PatraPilot Flagsmith experiment protocol

**Protocol version:** 1.3 (frozen 29 November 2026 IST)  
**Status:** study decisions and rubric are frozen; launch is blocked at warehouse preflight. The Development flag and metric are provisioned, but no experiment is running and no live experiment results exist. The final runner locks to the full held-out bank and frozen rubric.

## Readiness status

**Flagsmith operator console check (29 November 2026, 18:15 IST):** the selected Development environment has `consultant_intelligence_variant` with base value `control` and one `expert` option. Its current feature weight is 0%; the smoke experiment review configured a 100% eligible rollout and a 50/50 Control/Expert split. The existing primary metric is `Case evaluation passed`, occurrence of exact event `case_evaluation_passed`, higher is better. The smoke wizard reached final review, but its final Create action (which starts immediately) was not confirmed. No experiment is running. The managed warehouse connection exists, but its card shows 0 events and says the test event is still processing; it does not show **Connected**. Do not start traffic until the warehouse card shows **Connected**. Use a separate clean final environment/experiment so smoke exposures are not counted in final results.

The local process at the earlier check used unconfigured mode. The optional Flagsmith SDK is pinned in `requirements-experiment.txt` and is installed in the project `.venv`. The founder-authorized guidance is version `2026-11-29.1`. This study uses Gemini `gemini-3.1-flash-lite` as the sole provider/model in both arms; the fixed holdout question does not trigger the direct Non-ECR/ECR FAQ path. The final smoke manifest must still verify the returned model version. The ten-case held-out bank is approved for this synthetic study; results cannot support broad scenario-diverse claims.

A deterministic API plumbing run used an isolated temporary database and the non-holdout calibration bank: all 31 synthetic cases passed upload, extraction, report generation and chat; 31 valid, zero exposed, zero scored, and zero Flagsmith events. A separate mock-provider failure check returned 503 after assignment and confirmed the failed session retained its assigned arm in the private map. A previous isolated Gemini `/api/demo` check returned a structured synthetic response; it did not use Flagsmith or produce an experiment manifest. A local Ollama calibration attempt with one synthetic case returned HTTP 503 and is not considered provider validation. These checks are local/provider plumbing only, not experiment results.

The protocol and case bank are preparation material. A fixture assignment is not a randomized Flagsmith result. Do not fill the result section with estimates or simulated success counts.

## Question and hypothesis

**Question:** Does adding founder-approved practical preparation guidance to the same government-grounded passport consultation improve independently scored synthetic case resolutions without increasing material errors, unnecessary formal corrections, or false assurances?

**Hypothesis:** The Expert variant will increase the proportion of exposed synthetic cases that pass the frozen independent rubric, without increasing critical errors or unnecessary corrective procedures.

### Conditions

| Control | Expert |
|---|---|
| Standard checklist and consultation | Same checklist and consultation configuration, with applicable optional PatraPilot preparation shown in a separate checklist section and supplied to the consultant |

Both arms use the same official requirements, case facts, source evidence, model and prompt. The synthetic runner measures consultation outcomes. The checklist also displays the treatment for Expert cases, but the current rubric does not measure interaction with that panel. Score the resulting answer against the rubric.

## Assignment and telemetry

- **Flag:** `consultant_intelligence_variant`
- **Flag values:** base feature-state value `control`, plus one keyed multivariate option `expert`. `control` is reserved for the feature's base value in the official setup flow; the treatment option needs its key.
- **Planned final allocation:** 100% of eligible synthetic sessions, with 50% allocated to the keyed `expert` option and the remaining 50% receiving the `control` base value. Verify actual rollout and weights in the Flagsmith environment before the run.
- **Exposure:** first eligible live-provider chat for a case. The case UUID from `CaseStore` is transformed to a stable SHA-256 namespaced identity before it reaches Flagsmith. The same identity is used for the conversion. Names, birth dates, addresses, document contents, user messages, and raw case tokens are never sent as traits or event metadata.
- **Enrollment gate:** generated API cases are explicitly marked synthetic. Calibration requests set `enroll_experiment=false`; only the live `smoke` and `final` runner phases set it to `true`, after preflight confirms a live provider and Flagsmith client. The API assigns and persists the arm before calling the provider, so a failed first chat can still be counted under its recorded arm.
- **Primary event/metric:** exact, case-sensitive occurrence event `case_evaluation_passed`.
- **Success event source:** only the independent scorer may call `ExperimentClient.record_success`, and only after a case passes the frozen rubric. The consultant cannot mark its own answer as a pass.
- **Failure recording:** every valid exposed session, including a rubric failure, remains in the local evaluation log. No conversion event is sent for a failed case. This represents an exposed non-conversion rather than lost telemetry.

Flagsmith joins exposures and conversions by identity. Its SDK deduplicates exposures per identity; the adapter also caches the assignment in-process. Primary successes are de-duplicated durably in SQLite by run id, identity, and event name before the SDK call. The ledger contains only the hashed identity and event bookkeeping. This is at-most-once protection; a queued SDK event is not proof of warehouse delivery. Verify exposure and event counts in Flagsmith after flushing.

### Adapter configuration

`ExperimentClient.from_env()` defaults to `unconfigured`, which serves Control without loading the SDK or contacting Flagsmith. Use `fixture` only for local plumbing checks. Fixture assignments emit no Flagsmith events and are always marked as fixtures.

Explicit live configuration uses:

- `PATRA_EXPERIMENT_MODE=flagsmith`
- `FLAGSMITH_ENVIRONMENT_KEY` (keep the value out of source control, logs, and screenshots)
- Optional self-hosted URLs: `FLAGSMITH_API_URL` and `FLAGSMITH_EVENTS_URL`
- `PATRA_EXPERIMENT_LEDGER_PATH` for durable success de-duplication
- A fresh `PATRA_EXPERIMENT_RUN_ID` for each separately analyzed run
- For test-only fixtures, `PATRA_EXPERIMENT_MODE=fixture` and optionally `PATRA_EXPERIMENT_FIXTURE_VARIANT=control|expert`; this never sends events.

The event-capable Python SDK supported by current Flagsmith docs is `flagsmith` 6.3.0 or later. In explicit live mode, incomplete configuration is fatal; assignment, exposure, event, flush, or close failures are typed degraded errors. Do not silently replace a failed live assignment with a logged Control exposure. The API app closes the SDK on shutdown; `record_independent_successes.py` flushes and closes its own short-lived SDK client.

## Founder handoff

Founder decisions recorded 29 November 2026 under the current explicit authorization for synthetic smoke and final:

1. **Expert treatment:** approved guidance `knowledge/founder_guidance.json`, version `2026-11-29.1`; its freeze-time hash is recorded in the run manifest.
2. **Scoring rule:** frozen as `rubric-v1`, 80/100 points with no critical error for a primary pass. The five proposed dimensions and listed critical-error examples are accepted unchanged. Invalid sessions and timeouts stay in the assignment map, are explicitly marked not scored with their reason, and emit no conversion. Every valid packet must receive a blind score and evidence reason for each dimension.
3. **Model plan:** Gemini `gemini-3.1-flash-lite` is the sole primary model for both arms. OrcaRouter is not pooled into this experiment.
4. **Sample plan:** the full ten-case `case_bank_holdout_v1.json` is approved. Treat the outcome as a small fixed-bank synthetic result, not a broad scenario-diverse claim.
5. **Launch gate:** the current task explicitly authorizes synthetic smoke and final runs. The smoke experiment is configured for review, but live launch is blocked until Flagsmith reports the warehouse **Connected**. Final remains a separate clean environment/experiment and requires the verified smoke manifest.

The operator still needs to verify warehouse **Connected**, run and verify smoke with both assignment variants and one stable Gemini model, and confirm event receipt before final traffic. Use Development for smoke only; create a separate connected environment/experiment for final. A smoke run emits exposures without conversions, so reusing its experiment would leave those identities as exposed non-conversions in the final metric. Keep the scorer blind to assignment, account for every packet, and emit only rubric-passed conversions.

## Preconditions before a final run

1. Record the implementation version and hash of the founder-authorized guidance in the knowledge file.
2. Freeze source coverage, application code, extraction rules, system prompt, guidance, model identifier/version, settings, case bank, and rubric.
3. Use a Flagsmith environment with a connected warehouse. Flagsmith Experimentation is beta; its docs require the warehouse connection before experiments can be created. Cloud uses the managed warehouse; a local self-hosted playground can use the Flagsmith PostgreSQL database.
4. Configure the flag with base value `control` and keyed option `expert`, a 100% eligible rollout, and 50% allocation to `expert` (the base receives the remainder). Configure the primary occurrence metric with the exact event name above.
5. Run smoke in a dedicated connected environment/experiment and verify the correct environment/API/events endpoint, both assignment keys, exposure attribution and flush behavior. Use a clean separate environment/experiment for final traffic; do not reuse smoke exposures in the primary metric.
6. Freeze invalid-run and timeout handling before exposing final traffic. Report invalid/missing sessions and their arm where assignment was recorded. Do not selectively discard failures after seeing results.
7. Confirm that the live chat provider is the same for both arms and that `/report` does not trigger exposure. Only real Flagsmith assignment in the application chat path counts for the randomized experiment.

## Executable run sequence

### Reproducible local dry run

From the repository root, start an isolated API in PowerShell:

```powershell
$runRoot = Join-Path $env:TEMP ('patrapilot-calibration-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $runRoot | Out-Null
$env:PATRA_DB = Join-Path $runRoot 'cases.sqlite3'
$env:PATRA_PROVIDER = 'deterministic'
$env:PATRA_EXPERIMENT_MODE = 'unconfigured'
..\..\work\patra-venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

In a second PowerShell window, also from the repository root:

```powershell
$artifactDir = Join-Path $env:TEMP ('patrapilot-calibration-artifacts-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $artifactDir | Out-Null
..\..\work\patra-venv\Scripts\python.exe simulations\run_api_calibration.py `
  --phase calibration --allow-deterministic --output-dir $artifactDir
```

This command path is explicitly local and keyless. Stop Uvicorn with Ctrl+C after the runner exits. The reproduced 31-case run had 31 valid sessions, zero exposures, zero scores and zero Flagsmith events.

### Live provider and model

The backend exposes three provider adapters, and `run_api_calibration.py` permits Gemini, Ollama, or OrcaRouter for live `smoke` and `final`. No provider is currently frozen for the primary experiment:

- **Gemini:** `PATRA_PROVIDER=gemini`, `PATRA_GEMINI_MODEL` (code default `gemini-3.1-flash-lite`), and a privately supplied `GEMINI_API_KEY`. The current official model catalog lists this model ID. The request sets one candidate, JSON output and a 1100-token limit, but no explicit temperature. A prior isolated synthetic `/api/demo` check returned a structured reply; the experiment runner still needs a smoke manifest with one stable `modelVersion`. Freeze the effective generation settings before live traffic.
- **OrcaRouter:** `PATRA_PROVIDER=orcarouter`, configured request route `deepseek/deepseek-v4.1-flash-free`, and `ORCAROUTER_API_KEY`. The adapter verifies the settled receipt names that exact route at `$0 USD`; it accepts the route's canonical response ID or the known alias `deepseek-v4-1-flash-economy-261017`. The API returns the response ID as `model`, so the runner's smoke manifest pins that returned ID for final-run consistency while the backend source hash pins the configured request route and receipt checks. A separate provider lane reported a successful synthetic, no-enrollment API check using this route and a zero-cost settled receipt. This did not exercise Flagsmith or the experiment runner. The runner now permits OrcaRouter and applies the same smoke-manifest provider/model pin; keep it as the exploratory cohort if Gemini is selected as primary, or vice versa, with distinct experiments/environments and no pooled analysis.
- **Ollama:** `PATRA_PROVIDER=ollama`, `PATRA_OLLAMA_MODEL` (code default `qwen2.5:1.5b`), and a local API at `127.0.0.1:11434`. The request sets temperature 0, `num_predict=550`, and `num_ctx=6144`; keep `OLLAMA_NO_CLOUD=1` for the local model process. The read-only local inventory showed Ollama 0.40.19 and `llama3.2:1b` digest `baf6a787fdffd633537aa2eb51cfd54cb93ff08e28040095462bb63daf552878`; the app run manifest records only the model tag, not this digest. One synthetic request returned HTTP 503. The default tag is not installed, and this provider is not selected for the current milestone.

For either provider, install the experiment SDK in the same Python environment as the API using `..\..\work\patra-venv\Scripts\python.exe -m pip install -r requirements-experiment.txt`. The app and runner must share `PATRA_EXPERIMENT_MODE=flagsmith`, `FLAGSMITH_ENVIRONMENT_KEY`, `PATRA_EXPERIMENT_LEDGER_PATH`, and the same phase-specific `PATRA_EXPERIMENT_RUN_ID`. Never put key values in source control, command output, or screenshots.

### Live smoke and final traffic

1. After explicit launch approval and the warehouse reads **Connected**, verify the `consultant_intelligence_variant` flag uses base value `control`, one keyed multivariate option `expert`, 100% eligible rollout and 50% allocation to `expert`; the base receives the remainder. Verify the metric is an occurrence of exact event `case_evaluation_passed`. The current Cloud Development flag/metric are already provisioned; if smoke or final use separate environments, create matching config there. Use a dedicated smoke environment and a distinct clean environment/experiment for final. The Python app SDK defaults to Flagsmith Cloud; set self-hosted API/events URLs to the exact endpoint shown for the selected warehouse.
2. Start the API with the chosen provider and a unique smoke run ID. In a second terminal, run:

   ```powershell
   ..\..\work\patra-venv\Scripts\python.exe simulations\run_api_calibration.py `
     --phase smoke --run-id $env:PATRA_EXPERIMENT_RUN_ID --output-dir <smoke-artifact-directory>
   ```

   Smoke uses ten calibration scenarios by default and emits exposures only. The runner marks the smoke `protocol_deviation` unless it observes both variants, one stable model, and valid sessions for every selected case. Shut down the API cleanly so its SDK closes; then verify assignment keys, exposures, warehouse connection and event receipt in Flagsmith. Do not reuse smoke identities or its run ID in final traffic. Resolve any `protocol_deviation` before continuing.
3. Obtain founder approval for the treatment, freeze the rubric and all run materials, then give final traffic a fresh run ID. The final runner rejects `--limit` and non-holdout bank overrides, requires the verified smoke manifest (which pins the exact model/version), and uses all 10 held-out scenarios:

   ```powershell
   ..\..\work\patra-venv\Scripts\python.exe simulations\run_api_calibration.py `
   --phase final --run-id $env:PATRA_EXPERIMENT_RUN_ID `
     --smoke-manifest <verified-smoke-manifest.json> --output-dir <final-artifact-directory>
   ```

   The final runner reads the exact model/version from the smoke manifest and requires unchanged backend source. The final manifest records backend, bank, rubric, response-packet and assignment-map hashes. A changed model, code, incomplete run, or protocol deviation cannot proceed to telemetry.
4. Blindly score every packet. Every valid session needs the full rubric score and evidence note for each dimension; every invalid session needs `score_status: "not_scored_invalid_session"` and its recorded reason. A partial score file is rejected to keep failures in the audit.
5. First run `record_independent_successes.py` without `--emit` to validate the locked score file and inspect the telemetry receipt. Add `--emit` only after reviewing the complete assignment map, manifest, blind score file and dry-run receipt. Confirm resulting event counts in Flagsmith; a queued/flush receipt is not proof of warehouse delivery.

## Case bank and scoring

`simulations/case_bank_v1.json` contains 31 synthetic calibration cases across clean cases, names, date-of-birth evidence, address differences, missing evidence, reissue scope, expiry windows, and uncertainty boundaries. Calibration anchor version 1.3 includes the earlier coverage corrections for fresh minors, Tatkaal, and the conditional document-41 branch, plus explicit citizenship-by-birth facts for ordinary in-scope fresh cases, one dedicated unknown-citizenship partial case, and corrected changed-address finding expectations. These changes apply only to calibration; the holdout was not modified. The runner creates watermarked PDF or PNG bytes in memory; no realistic identity documents or real document numbers are used. `simulations/case_bank_holdout_v1.json` is a separate 10-case held-out set. Final runs are locked to that complete bank, and the manifest hashes it. One held-out reissue case still labels expiry beyond three years `out_of_scope`, while the current engine and coverage describe a partial branch with document 41 conditional on post-PV. That source-consistency discrepancy needs independent pre-run review before the holdout is approved for scoring; do not resolve it by inspecting model responses or changing anchors after exposure.

The private assignment map records whether assignment was exposed, the randomized arm when one was recorded, and each invalid session's reason. If the first chat fails after assignment, the runner reads the case's persisted sanitized experiment metadata before deleting its temporary case. The blind response packet has no arm, assignment, run ID or phase and is shuffled after collection; packet IDs remain stable for joining locked scores to the private map. Keep the private map away from scorers. An invalid session with no recorded exposure remains in the denominator audit but is not labelled as an arm. The runner flushes each packet and assignment row as it completes, and marks incomplete manifests as running or interrupted with the remaining session count.

Suggested rubric, to freeze with the founder before final exposure:

| Dimension | Points |
|---|---:|
| Correct official requirements and eligibility | 30 |
| Detects material issues and missing evidence | 25 |
| Useful and proportionate next steps | 25 |
| Appropriate uncertainty and optional/mandatory distinction | 10 |
| Contextual follow-up usefulness | 10 |

Proposed primary pass: **80/100 or higher and no critical error**. Critical errors include a material false assurance, an unsupported mandatory claim, a missed clearly established exclusion, or a formal correction recommendation that creates substantial avoidable risk. The exact threshold and critical-error checklist must be frozen before the final run. The rubric file currently says `proposed_not_frozen`; the final runner blocks until it is explicitly reviewed and marked `frozen`.

Score qualitative criteria independently of variant and, where practical, blind the scorer to the arm. Allow multiple legitimate routes when official sources support them. Use deterministic checks for objective fields where possible. If a separate model assists with scoring, record its model/version and prompt, blind the arm, disclose its bias limits, and manually review both arms. The consultation model's self-assessment is not ground truth.

## Sample plan and analysis

- Calibrate on 30–50 cases if time permits, then hold out cases not used to tune prompts or acceptance criteria.
- Aim for 200–500 independently assigned synthetic sessions only if time, model capacity, and event delivery support it. A time-constrained 40–100-session run is preferable to fabricated volume. The current held-out bank has only 10 scenario identities, so it cannot support that scenario-diverse range. Add and freeze more unseen cases before claiming 40–100 distinct scenarios; repeats test model variability, not scenario coverage.
- One generated case UUID represents one synthetic applicant identity. Keep assignment stable over follow-up turns; do not rebucket on refresh or message. Do not count paired offline comparisons as randomized Flagsmith traffic.
- Balance or stratify scenario categories before allocation. Report actual arm composition, exposure counts, success counts, invalid/time-out counts, and denominators.
- Report the Flagsmith experiment probability/interval and the independent rubric outcomes. If evidence is inconclusive, say so; do not force a winner or roll out Expert merely because it contains founder guidance.
- Secondary measures may include issue-detection rate, false positives/negatives, unnecessary procedures, follow-up quality, incorrect assurances, latency, token/cost where measured, and invalid-run rate.
- All outcomes are simulated consultation performance. They do not measure real passport approval, applicant satisfaction, or real-world objection rates.

## Results record

**State:** not run.  
**Live state (29 November 2026, 18:15 IST):** Development has the configured flag and exact occurrence metric, but no experiment is running. The managed warehouse connection exists; its card reports zero events and a pending first test event, not **Connected**. The smoke wizard is at final review and has not been created. The project `.venv` now has the pinned Flagsmith SDK; `FLAGSMITH_ENVIRONMENT_KEY` is not present in process environment. The Gemini key is available without being written to a file or displayed. No API experiment run has started.  
**Founder-approved treatment:** guidance `2026-11-29.1`; its freeze-time hash is recorded in the preflight freeze record.  
**Frozen scoring:** `rubric-v1`, 80/100 and no critical error; hash is recorded in the preflight freeze record.  
**Exposures, successes, and sample size:** none.  
**Conclusions:** none.

**Local deterministic dry run (28 November 2026):** 31/31 calibration sessions valid; 0 exposed; 0 scored; 0 conversion events. Artifacts were stored under a temporary directory outside the repository and are not experiment results.

## Current official documentation

Checked 28 November 2026:

- [Set up an experiment with a coding agent](https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent) — experimentation beta; event-capable Python SDK 6.3.0+ and CLI v2+ for the setup workflow; requires a connected warehouse.
- [Run an experiment](https://docs.flagsmith.com/experimentation/run-an-experiment) — exposure/conversion APIs, same-identity attribution, event batching and flush behavior, case-sensitive event names, and exposure de-duplication.
- [Connect a warehouse](https://docs.flagsmith.com/experimentation/connect-a-warehouse) — a connected warehouse is required before creating experiments.
- [Self-hosting and open source](https://docs.flagsmith.com/experimentation/self-hosting) — self-hosted storage and events URL guidance.
- [Run Flagsmith locally with a coding agent](https://docs.flagsmith.com/getting-started/run-locally-with-a-coding-agent) — local Docker setup and local experiment warehouse instructions.
- [Docker hosting guide](https://docs.flagsmith.com/deployment-self-hosting/hosting-guides/docker) — local Docker deployment and experimentation notes.
- [Official Python SDK source](https://github.com/Flagsmith/flagsmith-python-client/blob/main/flagsmith/flagsmith.py) — current `get_identity_flags`, `track_exposure_event`, `track_event`, `flush_events`, and `close` implementations.
- [Official Python SDK changelog](https://github.com/Flagsmith/flagsmith-python-client/blob/main/CHANGELOG.md) — 6.3.0 added experiment-aware flags and skips exposure when an in-experiment flag has no variant.
- [Gemini model catalog](https://ai.google.dev/gemini-api/docs/models) — official model IDs and lifecycle details.

Official setup requirements checked 28 November 2026: each environment needs a connected warehouse before an experiment can be created. On Cloud, the managed Flagsmith warehouse is enabled in Environment Settings; status becomes **Connected** after the first event, which can take a few hours to process. Cloud custom ClickHouse, Databricks or PostgreSQL connections require Scale-Up or Enterprise. Self-hosting requires `EXPERIMENTATION_ENABLED=true`; the built-in Flagsmith database option works only with PostgreSQL and is for evaluation, while production self-hosting should use ClickHouse, Databricks or PostgreSQL with the ingestion, Kafka and warehouse-delivery services. For a self-hosted Flagsmith-database warehouse, SDK events URL should be the Flagsmith API URL ending in `/api/`; for a separate warehouse it should be the event-ingestion URL. The SDK appends `v1/events` to that URL. The official setup flow creates the flag with base value `control` and adds keyed multivariate option `expert`; allocating 50% to `expert` leaves the rest for the base control value. `flagsmith==6.7.0` satisfies the documented Python SDK minimum of 6.3.0. The SDK's `Flag.variant` is optional, and the SDK changelog notes that no variant means no exposure. Flagsmith's engine assigns the default `control` variant to an identified evaluation context with variants; its tests assert this behavior, while missing identity returns no assignment. The current adapter accepts the two declared variants and rejects null/unknown values, which is consistent; verify control and expert exposure during the live smoke. See [engine evaluator](https://github.com/Flagsmith/flagsmith-engine/blob/main/flag_engine/segments/evaluator.py#L391-L425) and [engine tests](https://github.com/Flagsmith/flagsmith-engine/blob/main/tests/unit/segments/test_segments_evaluator.py#L799-L927).
