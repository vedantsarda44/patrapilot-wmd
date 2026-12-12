# PatraPilot architecture

PatraPilot is an independent chat-first preparation tool for a narrow, source-checked subset of Indian passport applications, not affiliated with Passport Seva or the Government of India. The chat is the single work surface; the case rail gives access to questions, document requirements, at-appointment notes, optional preparation, and source links.

```mermaid
flowchart LR
  Browser[Chat, case rail, document review] -->|general question or read-only sample| Vercel[Stateless Vercel API · api/index.py]
  Vercel --> Checklist[LocalChecklist · no provider]
  Checklist --> Vercel
  Vercel --> Browser
  Browser -->|local case bearer token| API[FastAPI · backend.app.main]
  Browser -->|PDF, PNG, JPEG · max 8 MiB/file| API
  API --> General[LocalChecklist · no provider]
  General --> API
  API --> Limit[Upload flag gate · body limit · 2 slots]
  Limit --> Extract[PDF text or optional local OCR]
  Extract --> Profile[Editable fields · provenance · corrections]
  Extract -->|objection notice: code only| Notice[OBJ code mapping · partial official list]
  Profile --> Compare[Deterministic field comparison]
  Registry[Verified source registry] --> Rules[Conditional requirements]
  Profile --> Rules
  Compare --> Report[Partial report · next step · citations]
  Rules --> Report
  Report --> Consult[Deterministic consultation by default]
  Notice --> Report
  Consult --> Browser
  Report -->|fictional cases only| Hosted[Optional Gemini / OrcaRouter]
  Report -->|local endpoint| Local[Optional Ollama]
  API --> Store[SQLite · encrypted case payload]
  Store -->|case UUID as AES-GCM AAD| Cipher[AES-256-GCM keyring]
  Store -->|random access token| Hash[SHA-256 token hash]
```

There are two runtime paths. The Vercel FastAPI function is `api/index.py`: it uses deterministic `LocalChecklist`, returns source links, does not initialize the SQLite case store, and does not call a hosted provider. It rebuilds the same fictional sample for each request. General chat and sample-case chat receive a bounded client history (up to six prior turns) for that request; PatraPilot does not persist the case or conversation. The browser holds chat in memory, while the API host still receives each request and may have separate platform logs. Case creation, edits, ratings, and uploads are rejected before request-body parsing. This is a read-only product preview, not real applicant preparation or document handling.

The local/main FastAPI path is `backend.app.main`. It uses the encrypted SQLite case store described below and keeps bounded case-specific chat history with mutable cases. In production read-only preview mode, the built-in fictional case is still a row in that encrypted store and follows the normal retention policy; its chat replies are returned without being appended to case messages. This is different from Vercel, which rebuilds the sample per request and has no case store. The local/main API is a local or single-instance evaluation path; its SQLite storage is not suitable for serverless or horizontally scaled deployment. The Vercel preview is a separate app entrypoint and does not use that store or its upload switches.

## End-to-end case flow

1. In the local/main path, the browser creates a case when the applicant asks a case-specific question or adds a document. The API returns a random case token; the browser keeps it in the current tab’s `sessionStorage` and sends it as a bearer token. There is no user account or account-recovery service. The Vercel preview instead serves only a fixed fictional sample and transient general chat; it does not create arbitrary cases.
2. Uploads accept PDF, PNG, or JPEG up to 8 MiB each. The browser requires an unchecked notice acknowledgement before sending. The API requires the current notice version and acknowledgement flag before extraction, then stores the version and server timestamp with the encrypted document record. This is not identity verification or proof of statutory consent; multipart bytes have already reached the API before route validation. The API caps the request body and allows two upload requests at a time. PDF text extraction and optional OCR run in the API process. Original bytes are not inserted in the case record; extracted fields, warnings, and provenance are.
   For a document classified as an objection notice, extraction is intentionally narrower: it retains only a printed `OBJnn` code and ignores names, file numbers, and other notice text. The current official list is partial; unreadable or unlisted codes route to the issuing Passport Office.
3. The case profile combines intake documents, explicit applicant confirmations, and document corrections. Intake conflicts remain visible until resolved. Corrections keep the extracted value as provenance.
4. The report evaluates only rules whose source records are verified. Unknown conditions keep a branch partial or unresolved. A field match is a candidate for applicant review; it does not establish the issuer, original-copy status, legal identity, or government acceptance. Adult Fresh Non-ECR comparisons for diploma, nursing, professional-degree, Permanent Immigration Visa, over-three-years-abroad and seaman-with-CDC evidence force manual review and make no qualification, recognition, immigration-status, travel-day, eligibility or acceptance decision. The travel-history group does not replace current-address proof. A limited objection map cites GOV-25 for OBJ02/05/08; separate official text covers show-cause replies, appeals after adverse action, and service grievances.
5. The report compares supported names, dates, and address fields; labels material versus review differences; links to government sources; and shows gaps. Mutable local/main case chat is stored with the encrypted case, capped at 40 messages, and sends at most the six most recent turns into consultation. The production read-only demo chat returns answers without saving turns. Stateless Vercel chat sends the current question and at most six prior turns in that request, then discards them at the application layer. Direct, source-cited answers cover recurring high-risk topics, including Non-ECR, DOB cutoffs, Tatkaal/name conflicts, minor attendance, address history, objections, service timelines, and differences between applicant-name and parent-name fields. Unsupported questions stay bounded to the current report or ask for clarification; `docs/chat-response-matrix.md` records the response boundaries. Gemini and OrcaRouter are rejected for non-synthetic cases in the local/main API; the Vercel function does not call them. Ollama can be configured for a local model endpoint.
6. Experience-derived preparation remains in a separate optional layer and never changes official requirements or source evidence. No Flagsmith experiment is active; exact wording for a future Expert treatment remains pending founder review.

## Requirement engine

`knowledge/requirements.json`, `minor_edges.json`, `reissue_edges.json`, `name_change_routes.json`, `reissue_particular_routes.json`, `tatkaal.json`, and `sources.json` are data-first registries. Each rule identifies its source IDs and qualifiers. `Knowledge.report()` evaluates normalized confirmed facts, gathers source citations, and keeps uncovered cases partial. Name-change and non-name Reissue route cards show cited booklet rows and referenced documents without treating those references as new mandatory-document rules. They do not validate Gazette/publication validity, medical evidence, name linkage, source-record correctness, or acceptance; unclear and combined routes remain manual review. Tatkaal prompts use applicant self-report questions against a dated GOV-05 portal capture and related booklet/Manual rows; they are not live eligibility checks. Positive or unsure answers route to Passport Seva; missing answers remain questions. A selected E.7/E.12 exclusion or unresolved E.8–E.10 route withholds the additional-document count. Only a complete negative self-report on a supported route can show the additional-document count, which is still not an eligibility decision.

The ordinary fresh-minor Normal branch asks about family circumstances, consent, passport validity and spouse-name endorsement, and age-dependent validity. Annexure C and D are not interchangeable. Parent-spouse endorsement and police-verification notes keep the current booklet and FAQ conditions visible, while the Passport Office’s final discretion remains explicit. A separate, narrowly scoped adoption route supports only the selected Normal / Fresh / Minor / adopted by Indian parents / both-parent-consent branch: adopter-parent address proof, DOB from the existing age-dependent rule, Annexure D, and one of the two selected GOV-03 adoption-evidence options. Booklet document 24 appears only when a valid parent passport with spouse name endorsed is present; the advisor's “carry if they possess passports” note remains optional advice. GOV-22 parent attendance is shown separately from Annexure D signatures and does not explain a specific PSK request. Foreign-parent adoption source conflicts and adoption-specific non-consent cases get no adoption checklist and are referred. PatraPilot does not assess citizenship or adoption validity, evidence authenticity, verification mode, or issuance. Other custody, guardianship, citizenship-by-registration/naturalisation, Tatkaal-minor, reissue-minor, and full-validity cases remain outside the supported path unless separately source-verified.

Objection notices use a separate small path: the parser keeps only an `OBJnn` token; applicant corrections remain document-scoped; and deterministic chat maps only OBJ02/05/08 from the partial official code list. Show-cause replies, adverse-action appeals, and service grievances cite separate official records. The original notice body is not placed in the case report or provider context by this feature. An unknown code, multiple candidate codes, or an unreadable code stays unresolved.

Experience-derived notes remain visibly separate from official requirements. They are contextual suggestions, not validated advice or a universal rule. Exact wording for an experiment treatment requires founder review.

## Data and security boundaries

In the local/main API, the `cases` table holds a case ID, a SHA-256 hash of the bearer token, a version, an expiry timestamp, and an authenticated ciphertext envelope for the case JSON. The payload is AES-256-GCM encrypted with a fresh 96-bit nonce and case-ID-bound associated data. Key IDs are stored with ciphertext so deployments can retain prior keys during a managed migration. Production does not create a fallback key: it requires an injected `PATRA_CASE_ENCRYPTION_KEYS` keyring. The Vercel stateless API has no `cases` table or persistent case payload; its health response reports encryption as not applicable.

On Windows development, a per-database random key is DPAPI-protected for the current user. Other development hosts create a per-database key file with owner-only permissions; do not use that mode for real applicant data. The database uses SQLite WAL, `secure_delete`, expiration cleanup, and checkpointing. A case expires after 30 days without API activity by default; `PATRA_CASE_RETENTION_DAYS` is limited to 1–365. Expired cases are cleaned at startup, at least hourly while the process is running, and on access. The periodic sweep is best-effort and local to one process. Case or document deletion removes the live record, checkpoints the WAL, and clears messages that could quote removed documents. It does not prove that separate backups, host logs, filesystem snapshots, or user exports were erased.

The Vercel stateless preview rejects uploads and case mutations in all configurations. The `backend.app.main` API rejects upload bodies before parsing in every mode unless both `PATRA_REAL_DOCUMENTS_ENABLED=1` and `PATRA_PRIVACY_REVIEWED=1`; these are explicit engineering gates, not evidence that privacy review occurred or legal approval. They apply only to `backend.app.main`; they do not enable uploads in `api/index.py`. The local/main built-in fictional case remains read-only in production, arbitrary user-created cases cannot be marked synthetic in production, and production also requires managed encryption keys at startup. A future public document-handling service needs HTTPS and a managed durable data store, secret management, tested backup/key recovery, strict log handling, rate limits, operator access controls, incident response, and a reviewed retention/deletion policy. The case-aware SQLite API is single-instance/local and is not ready for serverless or horizontally scaled production. The stateless read-only Vercel preview is a separate entrypoint; its public accessibility has not been verified.

See [privacy and data handling](privacy-and-data-handling.md) for the full data map and release gates.

## HTTP contract

The routes below describe `backend.app.main`, except `/api/general-chat`, which is transient in either path. The Vercel API exposes health, general chat, the generated fictional demo, and read-only fictional case/report/chat routes; every case mutation and upload is rejected. The Vercel function serves the frontend from `frontend/dist` through its own `api/index.py` entrypoint.

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/api/health` | Provider mode, knowledge version, verified source count, encryption, retention, current upload-notice version and synthetic-only state |
| `POST` | `/api/cases` | Create an empty or field-seeded case; returns a token once |
| `POST` | `/api/demo` | Create an explicitly fictional, watermarked demo case |
| `POST` | `/api/general-chat` | Public-preview general question; deterministic source-linked response, no case persistence |
| `GET` | `/api/cases/{id}` | Read case profile, uploads metadata, and messages |
| `PATCH` | `/api/cases/{id}/profile` | Confirm or clear normalized profile fields |
| `POST` | `/api/cases/{id}/documents` | Extract one PDF, PNG, or JPEG; requires `upload_notice_acknowledged=true` and the current `upload_notice_version`; optional asserted document type |
| `PATCH` | `/api/cases/{id}/documents/{doc_id}` | Correct fields or document type |
| `DELETE` | `/api/cases/{id}/documents/{doc_id}` | Remove document data and conversation that may quote it |
| `GET` | `/api/cases/{id}/report` | Return questions, requirements, differences, gaps, name-change route guidance, appointment and limited objection guidance, sources and optional tips |
| `POST` | `/api/cases/{id}/chat` | Ask a case-specific question |
| `PUT` | `/api/cases/{id}/experience-rating` | Save one 1–5 star experience rating for the case |
| `DELETE` | `/api/cases/{id}` | Delete the case and invalidate its token |

All case-specific routes require `Authorization: Bearer <token>`. API docs are enabled in development and disabled in production. Security headers include `no-store`, `nosniff`, `no-referrer`, clickjacking protection, and a same-origin CSP. HSTS is added only when the reverse proxy confirms HTTPS termination.
