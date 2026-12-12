# Synthetic validation tools

All included case banks and generated documents are fictional. The stress fixtures are watermarked and are not official documents. These tools validate selected code paths and assertions; they do not establish passport-rule accuracy or document acceptance.

## Checks

- Backend regression tests: run python -m pytest -q from the repository root.
- Frontend regression tests: run npm test --prefix frontend.
- Frontend production build: run npm run build --prefix frontend.
- Official source registry: run python research/verify_sources.py.
- Deterministic rule matrix: simulations/rule_matrix_runner.py generates synthetic profiles and checks selected invariants.
- Document stress harness: simulations/stress_runner.py exercises selected synthetic extraction, report, chat, and deletion flows.

The checked-in summaries record prior runs. Re-running them may produce different timing values because runtime and hardware differ. Do not compare those timings with production latency.

## Flagsmith

The historical synthetic experiment is archived and inconclusive. There is no active experiment configuration. Review the public-safe protocol in docs/experiment_protocol.md before designing a new study. Never put an environment key, provider key, applicant identity, or case bearer token into a run artifact.