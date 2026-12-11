# PatraPilot

**A source-linked preparation chat for Indian passport appointments.** PatraPilot reads an application, appointment receipt, or supporting document; asks for missing case facts; compares records; and explains the next preparation step with links to the government source behind it. Passport authorities decide eligibility, document acceptance, police-verification mode, and issuance.

## Product experience

The app has one conversation. Applicants can type, attach or drop PDFs and images, paste an image, review extracted fields, see flagged differences, and open a compact case checklist beside the chat. The first-run welcome turns the globe route into a short arrival: a document token follows the amber path, its line leads into the assistant greeting, and the greeting settles above the starter questions and composer. People can skip or replay the animation; reduced-motion preference opens the settled chat directly. The conversation uses deterministic, case-specific answers by default; optional providers remain separately configured. Founder-informed safety notes are shown as a separate optional layer when experiments are unconfigured; they do not change the official checklist. During an active experiment, Flagsmith controls that treatment. An uploaded document that resembles a requirement is a **possible match** for the applicant to check, not a promise of acceptance. The case rail also offers a source-linked appointment-day summary for preview, text download, or print/PDF; it defaults to omitting applicant profile values.

Public Passport Seva reference PDFs are guarded so instructions, service charters and matching Passport Rules Gazettes cannot populate an applicant's evidence fields. The Tatkaal undertaking is identified as its own form; printed document lists are not treated as applicant evidence, and completed selections require manual review. See the [official-artifact parser probe](simulations/official_reference_pdf_probe_2026-12-06.json) and its [reproduction script](simulations/audit_official_reference_artifacts.py). This probe does not validate applicant-document accuracy.

## Public hosted preview

The intended Vercel preview uses the same chat UI with a separate **stateless, read-only API**. It answers general questions deterministically with source links and rebuilds one fixed fictional sample for each request. PatraPilot does not save the preview case or chat. Case edits, ratings, and file uploads are rejected; do not send identity documents or identity numbers to the hosted preview. General chat text is sent to the service to produce an answer, and hosting logs may follow separate platform retention. This preview is for product walkthroughs, not real applicant preparation or document handling. A public Vercel deployment has not yet been created.

The Vercel FastAPI preset serves the Vite app from `frontend/dist`; `vercel.json` runs `npm --prefix frontend ci` and `npm --prefix frontend run build`. The FastAPI entrypoint is `api/index.py`. A deployment must be smoke-tested at `/api/health`, `/api/general-chat`, `/api/demo`, and the nested fictional case/report/chat routes before sharing its URL.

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

Coverage snapshot **2026-12-06.4** tracks 23 registered, verified official Passport Seva or Gazette sources. Runtime passport requirement rules remain a prioritized partial slice, not a complete national passport rules engine. The registry checks nine local archive hashes and 15 dated rendered-page snapshot hashes; snapshots are Markdown captures, not native HTML archives, and dynamic instructions must be rechecked before release. The service timelines are conditional standards, not guarantees. The 4 and 5 December Tatkaal captures differ on whether the exclusion list is described as indicative; current guidance preserves that discrepancy and directs name-change cases to the Passport Office. The application FAQ still has a broad 26 January 1989 birth-certificate answer; the chat explains it and follows the current DOB list and 2025 amendment for the exact 1 October 2023 cutoff. Implemented families include:

- Fresh adult Normal cases within the supported citizenship branch, DOB evidence, present-address proof, and selected Non-ECR cases. The exact DOB cutoff is retained, and the chat surfaces the broader FAQ discrepancy without weakening the amended rule. Non-ECR evidence comparisons cover education, age above 50, and limited adult Fresh applicant-only diploma, nursing, professional-degree, Permanent Immigration Visa/PR-card, over-three-years-abroad, and seaman-with-CDC routes. The new categories always require manual review; the engine does not verify qualification, issuer recognition, immigration status, aggregate stay days, or eligibility. Travel documents do not replace present-address proof. Spouse/dependent, tax, overseas-stay spouse, sea/deck-cadet and Government-service branches remain incomplete or referred.
- Selected adult Normal reissue rows, including expiry, exhausted pages, short-validity renewal, and partial lost/stolen/damaged branches.
- Tatkaal age-dependent additional-document counts, the current portal's listed exclusion categories screened through direct facts or grouped yes/no/unsure responses, and evidence. A positive, unsure or unanswered screen withholds the count; a clear applicant response does not establish eligibility.
- The ordinary fresh-minor Normal branch with conditional parent-address evidence, Annexure C/D separation, parent-passport endorsement choices, appointment attendance, and police-verification caveats; plus the selected Indian-parent adoption branch for both-parent consent, with two source-listed adoption-evidence options and conditional passport evidence.
- Source-linked name-change route cards for Fresh A.12/A.13 and Reissue E.1–E.6/E.13/E.14. The interface asks which official row may fit, keeps Fresh minors and unclear cases partial, and never marks Gazette, newspaper, or two-record evidence as validated. Tatkaal name-change rows that conflict across official sources route to the Passport Office.
- Source-linked Reissue row references for changes in sex, appearance, date of birth, place of birth, current address, signature and ECR deletion (E.7–E.12/E.15). Conditional items retain their printed conditions; empty Tatkaal cells are never treated as permission. These cards do not create mandatory rules, validate sensitive evidence, or decide acceptance. Combined and untested advisor cases stay referred.
- Deterministic chat explanations distinguish the applicant's intended passport name, a difference among name records, and a parent-name field; they explain the booklet's full-name/initial instructions and the Manual's limited minor-correction examples without inferring that a Gazette is required or that a case is accepted. See the [chat response evidence matrix](docs/chat-response-matrix.md).
- Minor-case chat answers distinguish the narrow Manual passage about two photo IDs in a damaged-passport Tatkaal reissue from ordinary minor requirements, and keep Annexure D, parent attendance, spouse-name endorsement and parent-passport police-verification conditions separate.
- A limited objection-notice path for OBJ02, OBJ05 and OBJ08, plus separate show-cause, appeal and service-grievance answers. Only the printed code is extracted from an objection notice. The official code page was not captured exhaustively; unknown or unreadable codes remain unresolved.

Unknown or uncovered conditions stay partial and link to Passport Seva. The current engine scope is domestic ordinary-passport preparation only; PCC, surrender certificates, LoC permits, diplomatic/official passports, overseas/consular applications, and citizenship renunciation require separate verified workflows and are out of scope. Adoption support is limited to the selected Indian-parent, both-parent-consent route; foreign-parent source conflicts and other adoption-consent situations get no adoption checklist. Special custody, guardianship, all other advisor branches, regional additions, Fresh-minor name changes, complex name-linkage cases, and many other reissue circumstances are not exhaustively implemented. Name-change route cards are not evidence validation or passport-approval decisions. Recent address history is collected for verification context; the current address proof requirement is not converted into a demand for Indian bills covering every preceding month. Birth-certificate advice remains based on the official cutoff and alternatives, not the founder’s age-based anecdote.

One unresolved reissue conflict is now called out for the exact Normal / Adult / Others / same-address / Non-ECR-yes / “Validity Due to Expire” profile: the live advisor marks present-address proof mandatory, while booklet row B.1 makes it conditional on an address change. PatraPilot keeps this profile partial and links both official sources; it does not infer a universal rule or treat either source as a waiver. Check with the jurisdictional Passport Office. Carrying suitable address evidence is labeled an optional precaution.

The current minor guidance separates two questions that are easy to conflate: Annexure D’s two-parent signatures and the separate attendance instruction. Passport Seva says both parents, or one parent carrying both parents’ passports, shall be present when a minor fresh passport or reissue is issued. Its police-verification FAQ has a separate conditional five-year-validity case and says the Passport Office makes the final decision. See the source links in the checklist and `knowledge/sources.json`.

The objection path is intentionally narrow. It extracts only an apparent objection code, offers applicant correction, and answers only the currently verified OBJ02, OBJ05 and OBJ08 entries. The official page is not fully archived, so other codes remain unresolved. In particular, OBJ05's published action is to clarify the name difference; it does not establish that a Gazette, affidavit, or any universal evidence set is required. See the source limitations and code actions in `research/source_evidence.md`.

## Privacy and release boundary

- The browser's file-picker, paste/drop, and chat-attachment flows show the configured PatraPilot host, extraction purpose, storage/retention summary, and deletion limit, and require an acknowledgement before sending bytes. Changing selected files resets the chat acknowledgement. The API requires the current notice version and acknowledgement flag before extraction, then records the version and server timestamp in the encrypted case payload. The record does not authenticate the applicant or establish statutory consent; multipart bytes have already reached the API before the route checks it. This is an engineering safeguard, not legal consent or production approval.
- Original upload bytes are processed for extraction and are not saved in the case record. Extracted fields, corrections, and bounded chat history are stored in an authenticated AES-256-GCM encrypted payload. The API returns a random bearer token and stores only its hash. For objection notices, extraction is restricted to the printed code; it ignores names and file numbers.
- Windows local-development keys are DPAPI-wrapped. Production refuses to start without a keyring injected from a managed secret store. The default expiry is 30 days after case activity and is configurable from 1 to 365 days.
- The current public-preview gate turns file uploads and case mutations off entirely and offers a preloaded, read-only fictional case. General questions use a deterministic, source-linked API route that stores no chat or case row; the browser holds that thread only in memory. The API still receives the question, so users are told to keep identity numbers out of general chat. In production, real uploads require both `PATRA_REAL_DOCUMENTS_ENABLED=1` and `PATRA_PRIVACY_REVIEWED=1`; those switches are implementation gates, not legal approval.
- The appointment-day text export and print/PDF view are generated in the browser. Profile details are omitted by default; an explicit per-case choice can include the profile, which may contain names, dates, addresses and sensitive answers. The downloaded or printed copy leaves the encrypted case store, so the user is told to keep it private and delete it when no longer needed. Document contents and raw mismatch values are not exported.
- This checkout is not a deployment-ready multi-user service. It uses local SQLite. Public launch still needs an approved hosting/database design, managed keys and backups, HTTPS, operational access controls, logging review, rate limits, a retention/deletion policy, security review, and legal/privacy review. This project does not claim compliance certification.

See [privacy details and the pre-launch checklist](docs/privacy-and-data-handling.md). DigiLocker integration is not implemented; current official partner onboarding findings are in [DigiLocker integration research](docs/digilocker-integration-research.md).

## Verification

Run backend tests, the official-source registry audit, and the deterministic rule matrix:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe research\verify_sources.py
.\.venv\Scripts\python.exe simulations\rule_matrix_runner.py --count 10000 --seed 20261205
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
- [Current build status](BUILD_STATUS.md)
- [Product handoff](../PatraPilot-Product-Handoff-2026-12-02.md)
