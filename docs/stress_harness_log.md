# Synthetic document stress-check summary

The stress harness creates invented, visibly watermarked documents and cases. It checks selected extraction fields, deterministic checklist decisions, safe-review states, API lifecycle, and cleanup. It does not use real applicant records or official forms as applicant data.


## Latest 1,500-case run — 12 December 2026

The current main-source harness completed **1,500 synthetic cases** across 27 scenario families in **19 minutes 4 seconds** (1.31 cases per second). It made 2,170 synthetic uploads, attempted OCR on 110 generated images, and checked 3,062 selected decision anchors. Extraction-anchor failures, decision-anchor failures, and total failures were all zero. The run used deterministic/unconfigured mode with no hosted provider and a reported API cost of $0; aggregate output was kept outside the repository and raw per-case records are not included in the public release.

This is an end-to-end harness result on invented fixtures. It is not a measurement of passport-decision accuracy, real-document OCR quality, legal correctness, officer acceptance, applicant experience, or production capacity.
## Earlier recorded 1,500-case run

The 6 December OCR-enabled synthetic run completed **1,500 cases** across 27 scenario families. It made 2,335 upload attempts: 2,170 were accepted and 165 were expected invalid-file, empty-file, or page-limit rejections.

- Extraction anchors: **9,404 / 9,404 passed**
- Selected decision anchors: **3,062 / 3,062 passed**
- Generated image documents: **110 / 110 processed**
- Exact-truth OCR anchors: **330 / 330 passed**
- Cautious name-review anchors: **110 / 110 passed**
- Fixture failures: **0**

The run used a deterministic local provider and an isolated temporary database. No Flagsmith traffic or hosted model consultation was part of this stress run.

## Interpretation

This is generated-fixture and harness evidence only. It is not a representative sample of applicant documents, an accuracy rate, legal validation, an officer-acceptance result, or a production-capacity benchmark. The separate 10,000-profile rule matrix also checks selected invariants only; it does not measure passport-decision accuracy.

Aggregate machine-readable summaries are stored under simulations/stress_runs/. Raw generated case records are intentionally excluded from the public release. The scenario fixtures and runner are included for reproduction. Do not treat these artifacts as real documents or as an official test corpus.
