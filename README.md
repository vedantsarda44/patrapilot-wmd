# PatraPilot

**A source-linked preparation chat for Indian passport appointments.** PatraPilot combines source-linked chat with a gated local document-extraction workflow tested only on fictional fixtures. Its read-only preview accepts questions and a fixed fictional sample, not uploads. The assistant asks for missing case facts, compares supported records, and explains next steps with official-source links. Passport authorities decide eligibility, document acceptance, police-verification mode, and issuance.

PatraPilot is an independent project and is not affiliated with Passport Seva or the Government of India. Links to official material identify sources; they do not imply sponsorship or endorsement.

## Product experience

The app has one conversation. Applicants can type, attach or drop PDFs and images when the local API's explicit upload gates are enabled, paste an image, review extracted fields, see flagged differences, and open a compact case checklist beside the chat. The first-run welcome brings an application sheet and appointment receipt into a question card; a short drawn connector resolves into an official-source cue. The art sits inside the chat welcome, while the prompt and composer are usable immediately. Reduced-motion preference presents the complete still illustration. The conversation uses deterministic, case-specific answers by default; optional providers remain separately configured. Experience-derived safety-net notes may appear in a separate optional layer; they are not official requirements or validated advice and do not change the official checklist. No Flagsmith experiment is currently active; exact wording for a future Expert treatment remains pending founder review. An uploaded document that resembles a requirement is a **possible match** for the applicant to check, not a promise of acceptance. The case rail also offers a source-linked appointment-day summary for preview, text download, or print/PDF; it defaults to omitting applicant profile values.

Parser tests against selected public Passport Seva reference PDFs suppress applicant fields from those tested instructions, service-charter and matching Passport Rules Gazette examples, and identify the Tatkaal undertaking separately. Untested PDFs or applicant files may behave differently; this probe does not validate applicant-document accuracy. See the [official-artifact parser probe](simulations/official_reference_pdf_probe_2026-12-06.json) and its [reproduction script](simulations/audit_official_reference_artifacts.py).

## Public hosted preview

The intended Vercel preview uses the same chat UI with a separate **stateless, read-only API** in `api/index.py`. It runs deterministic, source-linked general chat and rebuilds a fixed fictional sample per request; it does not initialize the encrypted SQLite case store or call a hosted model. PatraPilot does not save the preview case or chat. The short chat thread stays in browser memory, and each request may include up to six previous turns as context. The API receives the question, and hosting logs may follow separate platform retention. Case creation, edits, ratings, and file uploads are rejected before request parsing. Do not send identity documents or identity numbers to this preview. It is for product walkthroughs, not real applicant preparation or document handling. The current product code has not been deployed as a public preview, and no publicly accessible candidate deployment has been verified by unauthenticated smoke. An older Vercel project, patrapilot-wmd-pv, is READY but its domains are SSO-protected, it has zero environment variables, and it reports live=false.

The Vercel FastAPI preset serves the Vite app from `frontend/dist`; `vercel.json` runs `npm --prefix frontend ci` and `npm --prefix frontend run build`. A deployment must be smoke-tested at `/api/health`, `/api/general-chat`, `/api/demo`, and the nested fictional case/report/chat routes before sharing its URL.

The `backend.app.main` path is a separate case-aware API. It stores extracted fields, corrections, ratings, and up to 40 recent messages for case-aware chat in an AES-256-GCM encrypted SQLite payload. General chat is transient. In its production read-only preview, the built-in fictional case is stored in that encrypted case store under the normal expiry policy (30 days after activity by default), while demo chat turns are returned without being saved to the case. The Vercel preview does not use this store. HTTP document uploads in `backend.app.main` are disabled by default in every mode, including local development. Enabling them requires both `PATRA_REAL_DOCUMENTS_ENABLED=1` and `PATRA_PRIVACY_REVIEWED=1`; production also requires its managed keyring. These switches are technical gates, not proof that a review occurred. They do not enable uploads in the stateless Vercel preview. No real-applicant processing is approved, including a private pilot. Keep it disabled until the applicable technical, operational, legal, and privacy reviews are completed and evidenced.

## Run locally

Requirements: Python 3.13, Node.js 25, and PowerShell on Windows. From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
npm ci --prefix frontend
npm test --prefix frontend
npm run build --prefix frontend
$env:PATRA_PROVIDER = "deterministic"
$env:PATRA_EXPERIMENT_MODE = "unconfigured"
$env:PATRA_DB = "$env:TEMP\patrapilot-local\cases.sqlite3"
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). The API health route is `/api/health`. Development API docs are at `/docs`; production mode disables them.

The database path should be outside the repository. Windows development creates a random AES-256 key wrapped to the current Windows account with DPAPI. On other development systems the key file has restricted Unix permissions; use fictional data there. OCR is optional and runs locally when installed:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-ocr.txt
```

Use only fictional cases with hosted Gemini or OrcaRouter models. The app rejects hosted-model consultation for non-synthetic cases. Deterministic mode makes no model calls. To enable a real Gemini consultation for the built-in fictional case, inject `GEMINI_API_KEY` from a secret manager into the process environment, set `PATRA_PROVIDER=gemini` and optionally `PATRA_GEMINI_MODEL=gemini-3.1-flash-lite`, then start the API. Do not put the key in source control, logs, or a command-history entry. See the [synthetic provider smoke record](docs/gemini-synthetic-smoke-2026-12-03.md) for the exact test and its limits. For data handling, deployment gates, retention, and known limits, read [Privacy and data handling](docs/privacy-and-data-handling.md).

## Source-backed scope

Coverage snapshot **2026-12-06.4** tracks 23 registered, verified official Passport Seva or Gazette sources. Runtime passport requirement rules remain a prioritized partial slice, not a complete national passport rules engine. The registry checks nine local archive hashes and 15 dated rendered-page snapshot hashes; snapshots are Markdown captures, not native HTML archives, and dynamic instructions must be rechecked before release. A 12 December 2026 read-only spot-check retrieved GOV-06, GOV-07, and GOV-09 page bodies, but GOV-05 returned an empty body; it did not refresh the registry or validate all linked documents, advisor branches, regional practice, or runtime rules. See the [spot-check record](research/portal-recheck-2026-12-12.md). The service timelines are conditional standards, not guarantees. The evidence review records seven unresolved source conflicts and 17 known coverage gaps. The 4 and 5 December Tatkaal captures differ on whether the exclusion list is described as indicative; runtime guidance preserves that discrepancy and directs name-change cases to the Passport Office. The 5 December GOV-11 snapshot records a broad 26 January 1989 birth-certificate FAQ answer; its current wording was not rechecked on 12 December. The chat explains that captured discrepancy and follows the GOV-07 list rechecked on 12 December together with the 2025 amendment for the exact 1 October 2023 cutoff. Implemented families include:

- Fresh adult Normal cases within the supported citizenship branch, DOB evidence, present-address proof, and selected Non-ECR cases. The exact DOB cutoff is retained, and the chat surfaces the broader FAQ discrepancy without weakening the amended rule. Non-ECR evidence comparisons cover education, age above 50, and limited adult Fresh applicant-only diploma, nursing, professional-degree, Permanent Immigration Visa/PR-card, over-three-years-abroad, and seaman-with-CDC routes. The new categories always require manual review; the engine does not verify qualification, issuer recognition, immigration status, aggregate stay days, or eligibility. Travel documents do not replace present-address proof. Spouse/dependent, tax, overseas-stay spouse, sea/deck-cadet and Government-service branches remain incomplete or referred.
- Selected adult Normal reissue rows, including expiry, exhausted pages, short-validity renewal, and partial lost/stolen/damaged branches.
- Tatkaal age-dependent additional-document counts and screening against selected exclusion categories from dated portal captures; this is not exhaustive current portal coverage. A positive, unsure or unanswered screen withholds the count; a clear applicant response does not establish eligibility.
- The ordinary fresh-minor Normal branch with conditional parent-address evidence, Annexure C/D separation, parent-passport endorsement choices, appointment attendance, and police-verification caveats; plus the selected Indian-parent adoption branch for both-parent consent, with two source-listed adoption-evidence options and conditional passport evidence.
- Source-linked name-change route cards for Fresh A.12/A.13 and Reissue E.1–E.6/E.13/E.14. The interface asks which official row may fit, keeps Fresh minors and unclear cases partial, and never marks Gazette, newspaper, or two-record evidence as validated. Tatkaal name-change rows that conflict across official sources route to the Passport Office.
- Source-linked Reissue row references for changes in sex, appearance, date of birth, place of birth, current address, signature and ECR deletion (E.7–E.12/E.15). Conditional items retain their printed conditions; empty Tatkaal cells are never treated as permission. These cards do not create mandatory rules, validate sensitive evidence, or decide acceptance. Combined and untested advisor cases stay referred.
- Deterministic chat explanations distinguish the applicant's intended passport name, a difference among name records, and a parent-name field; they explain the booklet's full-name/initial instructions and the Manual's limited minor-correction examples without inferring that a Gazette is required or that a case is accepted. See the [chat response evidence matrix](docs/chat-response-matrix.md).
- Minor-case chat answers distinguish the narrow Manual passage about two photo IDs in a damaged-passport Tatkaal reissue from ordinary minor requirements, and keep Annexure D, parent attendance, spouse-name endorsement and parent-passport police-verification conditions separate.
- A limited objection-notice path for OBJ02, OBJ05 and OBJ08, plus separate show-cause, appeal and service-grievance answers. Only the printed code is extracted from an objection notice. The official code page was not captured exhaustively; unknown or unreadable codes remain unresolved.

Recognized unsupported or uncovered conditions are designed to stay partial and link to Passport Seva; unrecognized combinations may not be detected. The current engine scope is domestic ordinary-passport preparation only; PCC, surrender certificates, LoC permits, diplomatic/official passports, overseas/consular applications, and citizenship renunciation require separate verified workflows and are out of scope. Adoption support is limited to the selected Indian-parent, both-parent-consent route; foreign-parent source conflicts and other adoption-consent situations get no adoption checklist. Special custody, guardianship, all other advisor branches, regional additions, Fresh-minor name changes, complex name-linkage cases, and many other reissue circumstances are not exhaustively implemented. Name-change route cards are not evidence validation or passport-approval decisions. Recent address history is collected for verification context; the current address proof requirement is not converted into a demand for Indian bills covering every preceding month. Birth-certificate advice remains based on the official cutoff and alternatives, not the founder’s age-based anecdote.

One unresolved reissue conflict is now called out for the exact Normal / Adult / Others / same-address / Non-ECR-yes / “Validity Due to Expire” profile: the advisor branch observed on 3 December 2026 marked present-address proof mandatory; that branch result has not been reverified. Booklet row B.1 makes present-address proof conditional on an address change. PatraPilot keeps this profile partial and links both official sources; it does not infer a universal rule or treat either source as a waiver. Check with the jurisdictional Passport Office. Carrying suitable address evidence is labeled an optional precaution.

The dated minor-source captures separate two questions that are easy to conflate: Annexure D’s two-parent signatures and the separate attendance instruction. The 4 December 2026 GOV-22 snapshot says both parents, or either parent carrying both parents’ passports, shall be present at issue of a minor’s fresh passport or reissue. The 4 December GOV-23 police-verification FAQ snapshot records a separate conditional no-PV case for five-year validity and leaves the final decision to the Passport Office. Neither page was part of the 12 December spot-check, so their current wording was not rechecked then. See the source links in the checklist and `knowledge/sources.json`.

The objection path is intentionally narrow. It extracts only an apparent objection code, offers applicant correction, and answers only the currently verified OBJ02, OBJ05 and OBJ08 entries. The official page is not fully archived, so other codes remain unresolved. In particular, OBJ05's published action is to clarify the name difference; it does not establish that a Gazette, affidavit, or any universal evidence set is required. See the source limitations and code actions in `research/source_evidence.md`.

## Privacy and release boundary

- In the local/main case-aware API, the browser's file-picker, paste/drop, and chat-attachment flows show the configured PatraPilot host, extraction purpose, storage/retention summary, and deletion limit, and require an acknowledgement before sending bytes. Changing selected files resets the chat acknowledgement. That API requires the current notice version and acknowledgement flag before extraction, then records the version and server timestamp in the encrypted case payload. The record does not authenticate the applicant or establish statutory consent; multipart bytes have already reached the API before the route checks it. This is an engineering safeguard, not legal consent or production approval. The Vercel preview has no upload flow.
- In the local/main case-aware API, original upload bytes are processed for extraction and are not saved in the case record. Extracted fields, corrections, ratings, and up to 40 recent chat messages are stored in an authenticated AES-256-GCM encrypted payload. The API returns a random bearer token and stores only its hash. For objection notices, extraction is restricted to the printed code; it ignores names and file numbers.
- Windows local-development keys are DPAPI-wrapped. Production refuses to start without a keyring injected from a managed secret store. The default expiry is 30 days after case activity and is configurable from 1 to 365 days.
- The Vercel preview API (`api/index.py`) is a distinct stateless mode: it has no case database, rebuilds the fixed fictional case for each request, stores no chat, rejects case mutations and uploads before parsing request bodies, and calls no hosted model. General questions still reach the configured API host; only the browser keeps the short thread in memory, and platform logs may have separate retention.
- The local/main API (`backend.app.main`) uses SQLite and the encrypted case store. HTTP uploads are disabled in all configurations unless both `PATRA_REAL_DOCUMENTS_ENABLED=1` and `PATRA_PRIVACY_REVIEWED=1` are explicitly set. Production key injection is independently required. These switches are engineering gates, not evidence that a review occurred or legal approval, and they do not turn on uploads in the Vercel preview.
- The appointment-day text export and print/PDF view are generated in the browser. Profile details are omitted by default; an explicit per-case choice can include the profile, which may contain names, dates, addresses and sensitive answers. The downloaded or printed copy leaves the encrypted case store, so the user is told to keep it private and delete it when no longer needed. Document contents and raw mismatch values are not exported.
- The case-aware backend.app.main API uses local SQLite and supports only a local or single-instance deployment; this storage is not suitable for serverless or horizontally scaled hosting. The intended stateless Vercel preview is separate, and no publicly accessible candidate preview has passed unauthenticated smoke. Any real-applicant pilot still requires an approved hosting/database design, managed keys and backups, HTTPS, operational access controls, logging review, rate limits, a retention/deletion policy, security review, and legal/privacy review. This project does not claim compliance certification.

See [privacy details and the pre-launch checklist](docs/privacy-and-data-handling.md). DigiLocker integration is not implemented; current official partner onboarding findings are in [DigiLocker integration research](docs/digilocker-integration-research.md).

## Verification

Verification results for this source snapshot are summarized in BUILD_STATUS.md: backend and frontend regression suites, a production build, and the official-source integrity audit passed. The 10,000-profile deterministic matrix checks selected invariants, not accuracy. This repository has no current public deployment that has passed an unauthenticated live smoke test.

Run backend tests, the official-source registry audit, and the deterministic rule matrix:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe research\verify_sources.py
npm test --prefix frontend
.\.venv\Scripts\python.exe simulations\rule_matrix_runner.py --count 10000 --seed 20261212 --today 2026-12-12 --output simulations\rule_matrix_report_2026-12-12.json
npm run build --prefix frontend
```

The rule matrix checks distinct synthetic case profiles, report completion, citation grounding, and selected minor-branch invariants. It does not test OCR or measure real-world accuracy. The separate synthetic document stress harness is described in [its run log](docs/stress_harness_log.md). Frontend review notes and limitations are in [design QA](design-qa.md).

## Experiment history

The Flagsmith experiment and demo are historical hackathon work. The final synthetic run did not produce a defensible comparative effect estimate: eight of ten assignments returned complete answers, four passed the rubric, and one had a critical error; the control arm had only one exposure and no complete response. See [the final result](docs/flagsmith_final_result_2026-11-29.md). Do not present a winner or real applicant outcome from that sample. Any future experiment must use a newly frozen rubric and synthetic-only cases after the product and source coverage are independently reviewed.

## Project records

- [Architecture](docs/architecture.md)
- [Current local product walkthrough](docs/product-demo-script.md)
- [UI/UX reference brief](docs/uiux-reference-brief.md)
- [Motion research and implementation notes](docs/motion-design-research.md)
- [Chat response evidence matrix](docs/chat-response-matrix.md)
- [Privacy and data handling](docs/privacy-and-data-handling.md)
- [DigiLocker integration research](docs/digilocker-integration-research.md)
- [Source coverage](knowledge/coverage.json)
- [Case-gap source adjudication](research/case-gap-adjudication-2026-12-12.md)
- [Current build status](BUILD_STATUS.md)
