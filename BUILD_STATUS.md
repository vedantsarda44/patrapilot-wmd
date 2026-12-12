# Build status

**Updated:** 12 December 2026
**Status:** Development snapshot for review. This is not a production launch approval.

## Product and privacy state

- PatraPilot is a chat-first, source-linked preparation assistant for a limited subset of Indian passport cases. Passport Seva and the competent authorities make all eligibility, document-acceptance, police-verification, and issuance decisions.
- The default local/main API refuses uploads unless both PATRA_REAL_DOCUMENTS_ENABLED=1 and PATRA_PRIVACY_REVIEWED=1 are explicitly configured. Production also requires a managed encryption keyring. These are technical gates, not evidence of completed legal or privacy review.
- The separate stateless Vercel preview always rejects uploads and case mutations. No publicly accessible candidate deployment has been verified by unauthenticated smoke.
- No real applicant documents were used for the reported synthetic simulations.
- Experience-derived safety-net notes are optional and remain separate from the official checklist. They are not official requirements, document-acceptance predictions, or validated advice. Exact wording for a future Expert experiment remains pending founder review.
- DigiLocker access is research only. PatraPilot has no requester approval or DigiLocker integration.

## Source coverage and limits

The verified source registry contains **23 official source IDs**, with **9 local archive hashes**, **15 dated page-snapshot hashes**, and **1 branch-transcription hash**. **15 verified sources remain unarchived**. The runtime rule set is a prioritized partial slice, not a complete national rules engine. The evidence review records **7 unresolved source conflicts** and **17 known coverage gaps**. Recognized unsupported or conflicting branches are designed to remain partial or be referred; unrecognized combinations may not be detected. The [case-gap adjudication](research/case-gap-adjudication-2026-12-12.md) highlights five high-consequence areas: foreign-parent adoption document-list disagreement; exclusion recorded in dated Tatkaal portal captures versus older row-level entries (current portal wording is unverified); exactly-18 Tatkaal document count wording; unimplemented Non-ECR tax, dependant, and cadet routes; and the same-address expiry-reissue address-proof conflict. It also records dated branch freshness and cross-checks the 1 October 2023 DOB cutoff and minor-validity bands. These remain source-review caveats, not new runtime rules. Source counts and hashes do not measure correctness or completeness.

## Verification recorded for this source snapshot

- Candidate worktree re-run on 12 December: **333 backend tests passed in 34.55 seconds** (two upstream deprecation/future warnings); **38 frontend tests passed in 0.50 seconds**. The production Vite build passed earlier on this candidate (4,573 modules; JavaScript 344.94 kB, 103.01 kB gzip); the final edits since that build changed documentation only.
- Official-source integrity audit: **23 registered IDs checked; zero errors**.
- Deterministic rule matrix: **10,000 synthetic profiles** with zero failures among selected invariants. This is an invariant check, not an accuracy or approval-rate measurement.
- Candidate smoke with the updated isolated-test harness: **100 synthetic cases completed with zero failures in 147.9 seconds**. Output was kept outside the repository. The latest main-source run completed **1,500 synthetic cases across 27 families**, with 2,170 synthetic uploads, 110 OCR attempts, 3,062 selected decision-anchor checks, zero extraction-anchor failures, zero decision-anchor failures, and zero total failures, in 19 minutes 4 seconds; raw per-case records remain outside the repository. An earlier 1,500-case run also passed selected fixture anchors, including generated-image OCR checks. These runs measure only the harness and implemented paths on invented fixtures; they do not establish real-document extraction quality, passport-rule accuracy, officer acceptance, or applicant outcomes.
- Official-reference PDF probe confirms the parser suppresses applicant fields from selected public government reference artifacts. It does not validate applicant-document accuracy.
- Historical Flagsmith run: **10 synthetic exposures**; Control had one exposed provider failure and no scored response; Expert had nine exposures, eight scored responses, four rubric passes and one critical error. This run is inconclusive and cannot identify a winning variant.

These results describe the tested snapshot and fixtures. They are not a certification, representative evaluation, or evidence of passport issuance.

## Remaining release gates

Before any real-applicant processing, including a private pilot, the project still needs independent source and case review; a production hosting, storage, key-management and backup design; tested deletion and recovery; operational access control and log review; rate limits and incident response; accessibility and device checks; and applicable legal/privacy review. Keep real-document uploads disabled until the relevant controls have been reviewed and evidenced.

## Candidate provenance and deployment

This review candidate is based on public origin/main at d4226cd and preserves its history. Candidate commit `bc4862d` is pushed on `codex/patrapilot-one-shot-release`; draft PR [#1](https://github.com/vedantsarda44/patrapilot-wmd/pull/1) is open against `main` and remains unmerged. A preview deployment has not been created: two authenticated Vercel API attempts returned HTTP 429 because the GitHub API rate limit was exceeded, and no automatic branch deployment appeared. The existing Vercel project, `patrapilot-wmd-pv`, is SSO-protected, has zero environment variables, and reports `live=false`; no project protection, environment, domain, or production setting was changed. Retry the preview after the rate window; no publicly accessible candidate deployment has passed unauthenticated smoke. Screenshot recapture for the current welcome motion was unavailable, so archived visual captures should not be presented as current-transition evidence.
