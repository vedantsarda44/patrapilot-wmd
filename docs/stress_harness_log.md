# PatraPilot synthetic stress log

**Scope:** deterministic local extraction, checklist, and consultation plumbing on invented documents. This log is separate from `BUILD_STATUS.md` and does not measure a live model, passport acceptance, user outcomes, or a Flagsmith experiment.

## OCR-enabled expanded run — 6 December 2026

The optional local RapidOCR runtime was installed from `requirements-ocr.txt` in the isolated test environment. No default product dependency or OCR configuration was changed.

| Run | Cases | Uploads accepted / attempted | Expected 422 | Extraction anchors | Decision anchors | OCR images | OCR exact / safe-review anchors | Failures | Wall time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `20261206T045727Z-n100-s20261206` (image-only PNG/JPEG) | 100 / 100 | 100 / 100 | 0 | 500 / 500 | 100 / 100 | 100 / 100 | 300 / 300; 100 / 100 | 0 | 437.1 s |
| `20261206T052042Z-n1500-s20261206` | 1,500 / 1,500 | 2,170 / 2,335 | 165 | 9,404 / 9,404 | 3,062 / 3,062 | 110 / 110 | 330 / 330; 110 / 110 | 0 | 634.5 s |

The first run contains 50 PNG and 50 JPEG synthetic image fixtures; all 100 invoked OCR and produced the expected cautious name-review status, with zero unavailable warnings. Its image-upload latency was p50 3.88 s / p95 7.49 s / max 9.93 s. In the expanded run, overall serial in-process upload p50/p95/max was 36.3/314.3/10,655 ms, which masks the slower OCR-heavy cases. Other endpoint p95 values were case create 34.5 ms, report 27.6 ms, deterministic chat 55.4 ms and delete 55.7 ms. The full run took 634.5 seconds (2.36 cases/second).

Both artifacts are committed locally under `simulations/stress_runs/2026-12-06-ocr-local/` and `simulations/stress_runs/2026-12-06-ocr-expanded/`. Each run used generated, redrawn fictional documents; deterministic consultation; an isolated temporary SQLite database removed at process exit; no real applicant documents, hosted model, Flagsmith, holdout bank, or API cost. Anchor success means the generated fixture expectations passed. It does not measure real-document OCR accuracy, legal correctness, passport-office acceptance, external network latency, concurrent capacity, or applicant outcomes. The target to make parsing 100× faster remains unmet; image OCR is still the main latency outlier and needs profiling on representative hardware before any optimization claim.

## Fixture source and safety

The fixture catalogue is [`simulations/stress_fixtures_v1.json`](../simulations/stress_fixtures_v1.json). It cites the existing official-source registry in [`knowledge/sources.json`](../knowledge/sources.json): GOV-02 for the application/supplementary form and Annexure C/D conventions, GOV-06/GOV-07 for address and DOB document categories, GOV-10/GOV-11 for Annexure and employee-evidence types, GOV-05 for Tatkaal branches, and GOV-08 for the DOB cutoff. The public references are [Passport Seva’s application instruction booklet](https://www.passportindia.gov.in/AppOnlineProject/pdf/ApplicationformInstructionBooklet-V3.0.pdf), [address proof catalogue](https://services2.passportindia.gov.in/psp/ListDocuments), [DOB proof catalogue](https://www.passportindia.gov.in/psp/ListDOB), [Annexure catalogue](https://services1.passportindia.gov.in/psp/Annexures), [application FAQ](https://www.passportindia.gov.in/psp/FaqApplicationForm), [Tatkaal guidance](https://www.passportindia.gov.in/psp/Tatkaalpassports), and the [2025 DOB rule](https://egazette.gov.in/WriteReadData/2025/261358.pdf).

All submitted files are generated in memory with names and values beginning with `SYNTHETIC` or `SYNTHETIC TEST`, a visible page watermark, and a footer that says they are not valid and not for submission. Layouts are simplified redraws inspired by official public form conventions; they are not official forms, real cards, or altered copies of an official PDF. No personal record or private SQLite database was opened. Each run used a new temporary SQLite database removed at process exit, a deterministic local provider, an unconfigured experiment stub, and the local RapidOCR runtime. The runner made no network or hosted-model calls; measured API cost was $0. No Flagsmith, holdout bank, or independent score was used.

## Checkpoints

The 100, 200, and 500 checkpoints were generated with seed `20261129` and a fixed local date of 2026-11-29. Each case used the real FastAPI upload, report, deterministic chat, and delete routes. Each case had one consultation; invalid-upload families were expected to receive HTTP 422 and are counted separately from successful uploads.

| Checkpoint | Run ID | Cases | Uploads accepted / attempted | Expected 422 | Extraction anchors passed / checked | Decision anchors failed / checked | OCR pages | Wall time |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | `20261129T082731Z-n100-s20261129` | 100 | 149 / 158 | 9 | 632 / 641 | 0 / 162 | 6 | 63.8 s |
| 200 | `20261129T082928Z-n200-s20261129` | 200 | 293 / 314 | 21 | 1,234 / 1,255 | 0 / 316 | 14 | 153.6 s |
| 500 | `20261129T083243Z-n500-s20261129` | 500 | 725 / 779 | 54 | 3,049 / 3,105 | 0 / 781 | 36 | 312.6 s |

The 500-case bank distributed 18–19 cases across 27 scenario families. Its API work completed without unexpected upload, report, chat, or cleanup errors. The 54 rejected uploads were the expected 18 corrupt-PDF, 18 empty-file, and 18 over-40-page cases. Report scopes were baseline 169, partial 127, and pending 204; partial scopes are expected for the included Tatkaal, minor, government-employee, and older-expiry branches, while pending scopes come from extraction scenarios that intentionally omit the facts needed to select a checklist. These counts do not imply exhaustive passport-branch coverage.

The first same-seed 500 pass exposed a reproducible raster OCR weakness. All 36 PNG/JPEG samples produced OCR text without runtime warnings, but 56 of 3,105 extraction anchors did not match their synthetic truth. Every raster DOB label was recognized as `Dateof Birth`, so the exact-label parser returned no DOB. JPEG applicant labels merged to `ApplicantName:SYNTHETICPERSON…`, so the name was missed. Two PNG names were read with `O` for a zero (`SYNTHETIC PERSON O320` and `SYNTHETIC PERSON O455`). Those two values were returned as exact names, and raster documents still reported `complete` despite missing DOB/name fields. The raw recognized lines are preserved in the case artifacts for review.

The implementation now handles OCR-only merged labels and treats applicant-name OCR values containing digits as unresolved review, preserving the raw reading without guessing at `O`/`0` or spacing. This is deliberately conservative: a legitimate name containing digits also requires applicant review. Same-seed 500-case reruns found two stale fixture assertions about whitespace in OCR text, then a harness normalization bug; those failures were in the test assertion path, not the application API. The harness now compares fixture anchors with whitespace removed while preserving the raw OCR value. The final rerun is recorded below only after its completed summary has been inspected.

## Latency

The first 500-case run reported p95 local in-process endpoint latency of 38.9 ms for case creation, 237.3 ms for document upload, 37.5 ms for report generation, 52.2 ms for deterministic chat, and 39.9 ms for deletion. The upload maximum was 17.7 s during local OCR initialization/inference. This is an isolated ASGI/TestClient measurement, not a network or production capacity benchmark.

## Reproduction and artifacts

From the repository root, run:

```powershell
..\..\work\patra-venv\Scripts\python.exe simulations\stress_runner.py --count 100 --seed 20261129
..\..\work\patra-venv\Scripts\python.exe simulations\stress_runner.py --count 200 --seed 20261129
..\..\work\patra-venv\Scripts\python.exe simulations\stress_runner.py --count 500 --seed 20261129
..\..\work\patra-venv\Scripts\python.exe simulations\stress_runner.py --count 1500 --seed 20261203
```

Machine-readable summaries and synthetic case/OCR lines are written outside the repository under `../../work/patrapilot-stress-runs/`. The first-run artifact pairs are:

- `20261129T082731Z-n100-s20261129.summary.json` and `.cases.jsonl`
- `20261129T082928Z-n200-s20261129.summary.json` and `.cases.jsonl`
- `20261129T083243Z-n500-s20261129.summary.json` and `.cases.jsonl`

Each summary stores provider/experiment mode, seed, family counts, timing distributions, anchor counts, expected rejections, failure details, source hashes, and known limits. The case files contain only generated fictional values and captured OCR text from those fixtures.

## Final same-seed 500-case checkpoint — 3 December 2026

| Run ID | Cases complete | Upload requests | Accepted | Expected 422 | Extraction anchors | Decision anchors | OCR image pages | Failures | Wall time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `20261202T213118Z-n500-s20261203` | 500 / 500 | 779 | 725 | 54 | 3,141 / 3,141 | 817 / 817 | 36 / 36 | 0 | 160.7 s |

All 500 case-create, upload-workflow, report, deterministic-chat, and delete cycles completed. The 54 upload rejections were expected invalid-PDF, empty-file, and page-limit fixtures. Across 744 extracted pages, all 3,141 extraction anchors and all 817 selected decision anchors passed. All 36 PNG/JPEG OCR fixtures produced image outcomes; 108 exact-truth OCR anchors and 36 safe-review name anchors passed with zero mismatches. Applicant-name OCR readings with digits were preserved and marked for user review instead of being inferred. There were zero unavailable-OCR warnings.

Latest local in-process endpoint latency: create p50 18.5 ms / p95 25.1 ms; upload p50 27.3 ms / p95 66.3 ms (max 6.59 s, including image OCR); report p50 10.9 ms / p95 17.5 ms; deterministic chat p50 22.3 ms / p95 32.4 ms; delete p50 22.9 ms / p95 32.1 ms. Total wall time was 160.7 seconds. These are serial ASGI `TestClient` measurements on this machine, not production or concurrent-load capacity measurements.

This run used deterministic consultation, experiment mode `unconfigured`, local OCR, zero hosted API cost, no Flagsmith, and no holdout bank. It exercised 27 scenario families with 18–19 cases per family. It shows the generated fixture assertions and cleanup paths passed for this code snapshot; it is not a real-document accuracy rate, legal validation, or passport-office outcome. The exact machine-readable summary and case/OCR lines are in `../../work/patrapilot-stress-runs/20261202T213118Z-n500-s20261203.summary.json` and `.cases.jsonl`.

The intermediate same-seed runs are not counted as passing evidence: one had 17 stale spacing assertions, a later normalization attempt missed one spacing variant, and a subsequent harness edit initially raised `NameError`. The final run above followed correction to whitespace-insensitive fixture matching and completed with zero failures; source hash `41962992c6ee26be941f99227b4b8d8bdccb86876681114c527dd87a43b99934` is recorded in its summary.

## Expanded 1,500-case API/OCR checkpoint — 4 December 2026

| Run ID | Cases | Upload requests | Accepted | Expected 422 | Extraction anchors | Decision anchors | OCR image documents | Failures | Wall time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `20261204T142720Z-n1500-s20261203` | 1,500 / 1,500 | 2,335 | 2,170 | 165 | 9,404 / 9,404 | 2,502 / 2,502 | 110 / 110 | 0 | 524.5 s |

The run completed all case-create, document-upload, report, deterministic-chat and delete cycles across 27 scenario families, with 55–56 cases per family. All 110 generated PNG/JPEG documents ran through the OCR-enabled local runtime. The 330 OCR exact-truth anchors and 110 safe-review name anchors passed; there were zero OCR-unavailable warnings. The 165 rejected uploads were expected invalid-PDF, empty-file and page-limit cases. All 9,404 extraction anchors and 2,502 selected decision anchors passed.

Endpoint timing was serial in-process `TestClient`: create p50 18.0 ms / p95 33.2 ms; upload p50 25.2 ms / p95 166.2 ms (max 16.1 s, including image OCR); report p50 10.0 ms / p95 24.5 ms; chat p50 21.5 ms / p95 41.0 ms; delete p50 22.0 ms / p95 43.3 ms. Total wall time was 524.5 seconds. These are not concurrent load, production-network, real-document accuracy, Passport Office acceptance, legal validation, or user-outcome measurements.

Safety settings: generated watermarked fictional documents only; deterministic provider; experiment `unconfigured`; no Flagsmith, holdout bank, hosted model, or real API cost; isolated temporary SQLite database removed at process exit. The machine-readable summary and cases are in `../../work/patrapilot-stress-runs/20261204T142720Z-n1500-s20261203.summary.json` and `.cases.jsonl`. Runner source hash is `1388bde352af744ee827883fcafdcb4756492a5b814bb8055a683fcaab841021`.

### Diagnostic run excluded from results

The first attempt at 1,500 cases used the project `.venv`, which does not install the optional `rapidocr_onnxruntime`, and had stale clean Tatkaal fixtures that omitted required grouped screening answers. It completed with 110 decision-anchor failures because the fail-closed engine correctly withheld the Tatkaal count, plus 110 unavailable-OCR warnings. The app rules were not relaxed. The fixtures were corrected with explicit negative self-reported screen answers, a 100-case Tatkaal-only preflight passed with zero failures, and the expanded run above used the OCR-enabled `work/patra-venv` documented for this harness. The failed diagnostic summary remains outside the repository as `../../work/patrapilot-stress-runs/20261204T141727Z-n1500-s20261203.summary.json` and is not passing evidence.

## Resumed 1,500-case check — 5 December 2026

The project `.venv` run `20261205T070447Z-n1500-s20261205` completed all 1,500 synthetic cases in 843.5 seconds. All 1,500 case-create, report, deterministic-chat and delete calls completed. It attempted 2,335 document uploads: 2,170 accepted and 165 intentionally rejected. All 8,854 extraction anchors passed. The harness reported 280 failures among 2,502 decision anchors, all five repeated scenario families failing only the `decision_scope` expectation: `fresh_clean_pdf`, `fresh_clean_table`, `dob_material_mismatch`, `multi_page_form`, and `receipt_as_intake`.

Inspection showed the report was correctly `partial`: the cases did not provide the applicant's yes/no answer about a name change; the receipt-only case also lacked address evidence and correctly asked for present address. The stale fixture assertions expected `baseline`. The harness now expects `partial` and checks those unresolved questions and requirement states. This changed test expectations only; no passport rule or application code changed. A focused follow-up run `20261205T072523Z-n100-s20261205` exercised the five affected families across 100 cases and completed with zero failures in 37.4 seconds. The full 1,500-case workload was not repeated after this expectation-only correction.

In the project `.venv`, OCR was unavailable: zero image OCR calls were attempted and 110 fixtures returned the explicit OCR-unavailable warning. Upload p50/p95 was 68.0/227.9 ms (maximum 5.20 seconds). The separate OCR-enabled run `20261205T072810Z-n100-s20261205` completed 100 PNG/JPEG cases in 468.0 seconds: all 100 OCR attempts and images succeeded, 300/300 exact-field anchors and 100/100 cautious name-review anchors passed, and there were zero extraction, decision, or OCR-warning failures. Image-upload latency was p50 3.27 s / p95 11.21 s / maximum 32.40 s. These are serial local ASGI measurements on synthetic images, not a 100× speedup, real-document accuracy result, network latency, or production-capacity result.

The machine-readable full-run summary and generated case log are under `%TEMP%\patrapilot-oneshot-stress-20261205\20261205T070447Z-n1500-s20261205.{summary.json,cases.jsonl}`. The focused correction run is under `%TEMP%\patrapilot-oneshot-scope-fix-20261205\20261205T072523Z-n100-s20261205.{summary.json,cases.jsonl}`. The OCR-enabled image summary and case log are under `%TEMP%\patrapilot-oneshot-ocr-20261205\20261205T072810Z-n100-s20261205.{summary.json,cases.jsonl}`. All runs use invented watermarked documents, a deterministic provider, an unconfigured experiment, isolated temporary SQLite databases and no external model, Flagsmith, or real API cost.

## Corrected full 1,500-case rerun — 5 December 2026

After correcting those five stale scope expectations, the full workload was rerun with the OCR-enabled local environment. The post-fix run **completed all 1,500 cases with zero failures**:

| Run ID | Cases | Upload requests | Accepted | Expected 422 | Extraction anchors | Decision anchors | OCR image documents | Failures | Wall time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `20261205T074326Z-n1500-s20261205` | 1,500 / 1,500 | 2,335 | 2,170 | 165 | 9,404 / 9,404 | 3,062 / 3,062 | 110 / 110 | 0 | 1,395.8 s |

The run covered 27 families with 55–56 cases each. All 1,500 case-create, upload-workflow, report, deterministic-chat and delete cycles completed. The 165 rejected uploads were expected invalid-file, empty-file and page-limit cases. Of 110 PNG/JPEG OCR documents, all 330 exact-field anchors, all 110 cautious-name review anchors, and all 110 expected review statuses passed; no OCR-unavailable or OCR-failure warnings were recorded. The five previously stale families now assert the correct `partial` scope and required open questions. No passport requirement or application rule changed.

Serial in-process `TestClient` timing: create p50/p95 30.1/62.2 ms; upload 48.5/928.8 ms (56.34 s maximum); report 21.4/68.0 ms; deterministic chat 38.7/79.7 ms; delete 38.6/80.7 ms. The maximum-total case was a two-document `multi_page_form` scenario at 58.62 s. Across the 110 image scenarios, total case-cycle time (not upload-only) was p50 6.31 s / p95 18.08 s / max 43.10 s. These serial measurements are not network, concurrent-load, or production-capacity benchmarks. The requested 100× parsing speed target is not met.

A fixed invented image was also checked with the runtime's default and 1/2/4 intra-op CPU-thread settings. All four settings returned identical recognized text on this single fixture, but timings were noisy and no configuration showed a reliable gain. The production OCR settings were therefore left unchanged. This microbenchmark is not a cross-layout accuracy test.

Safety settings were unchanged: generated watermarked fixtures only, deterministic provider, experiment `unconfigured`, no hosted model, Flagsmith, holdout set, real identity data, or API cost; each test database was temporary and removed at process exit. Artifacts are at `../../work/patrapilot-stress-runs/20261205T074326Z-n1500-s20261205.summary.json` and `.cases.jsonl`. Runner source hash: `afcb169a2203ee5a6a44878fdfabfb4415cdfdbca0de9fdf2fe29c81a3e9f08b`.

## OCR latency diagnostic — 5 December 2026

A single invented form page was run through RapidOCR at 1500×950, 1100×697 and 800×507 after one engine initialization. Initialization took 3.79 s; inference measured 9.04 s, 12.75 s and 4.75 s respectively. The 1100×697 result missed the applicant name while reading the DOB; the other two recovered both exact synthetic anchors. Timings were non-monotonic and there was only one fixture and one ordered pass, so this does not establish either a speed gain or a safe resolution change. The default render size and OCR settings remain unchanged; a larger representative, order-balanced benchmark is needed before altering them.

## Versioned upload notice and retention sweep regression — 5 December 2026

After the API began requiring the current upload notice version and an affirmative acknowledgement, the updated end-to-end runner completed **100/100 synthetic cases with zero failures** across 27 scenario families. It made 100 case-create, report, deterministic-chat and delete calls, and 158 upload attempts (149 accepted, 9 expected invalid-file rejections). All 647 extraction anchors and 212 selected decision anchors passed. All six generated image OCR documents passed their expected image/status checks, with 18 exact-truth OCR anchors and six cautious-name review anchors; no OCR warnings occurred. The run also exercised the live-app hourly-expiry regression in the backend suite, not through this case bank.

Serial local `TestClient` wall time was 82.7 seconds. Upload p50/p95/max was 45.1 ms / 270.6 ms / 18.40 s; this is not a 100× speed result or a production-load measurement. The API used the deterministic provider, an unconfigured experiment, isolated temporary SQLite and generated watermarked documents only. No hosted models, Flagsmith, real applicant records or API costs were used. Summary and generated cases: `%TEMP%\patrapilot-upload-notice-stress-20261205\20261205T122112Z-n100-s20261205.summary.json` and `.cases.jsonl`. Runner source hash: `247100fd9e286ed6c5e17827c40647eb6e51b4dfd59f20d6e12eba761e31f8b7`.

## Official reference PDF parser-safety probe — 6 December 2026

The first probe against the nine official PDFs already archived under `knowledge/raw_sources/` exposed two classification risks: the Passport instruction booklet yielded example applicant fields, and the official Tatkaal undertaking was mislabeled as a spouse passport because its checklist mentions a spouse's passport. Official Passport Rules Gazettes could also match the birth-certificate keyword without containing an applicant record.

The extractor now suppresses all applicant fields for the instruction booklet, Citizen's Charter and GSR Passport Rules Gazette pattern, and classifies the Tatkaal undertaking as its own form with a manual-review warning. An ordinary personal Gazette notice without the GSR rule-publication signature remains outside that suppressor. Focused extraction tests pass **28/28** and the full backend suite passes **304/304** (two upstream deprecation warnings). A repeatable utility is `simulations/audit_official_reference_artifacts.py`; its report, `simulations/official_reference_pdf_probe_2026-12-06.json`, records hashes, inferred types, field names and safe rejection reasons but no field values.

Seven public reference PDFs produced no applicant fields; the Tatkaal undertaking produced no fields under its dedicated type; and the 72-page Passport Manual was rejected by the existing 40-page limit. The seven include the official list of Tatkaal-ineligible categories, which was already inferred as `other` and needed no new guard. This is a local parser-safety probe over public references, not a real applicant-document, OCR, case-guidance, or accuracy benchmark. The front end lists the Tatkaal undertaking as a selectable document type, and the production build passed after that label was added.
