# PatraPilot architecture

PatraPilot is a chat-first preparation tool for a narrow, source-checked subset of Indian passport applications. The chat is the single work surface; the case rail gives access to questions, document requirements, at-appointment notes, optional preparation, and source links.

```mermaid
flowchart LR
  Browser[Chat, case rail, document review] -->|case bearer token| API[FastAPI]
  Browser -->|PDF, PNG, JPEG · max 8 MiB/file| API
  Browser -->|stateless general question · public preview| API
  API --> General[LocalChecklist · no provider]
  General --> API
  API --> Limit[Body limit · 2 upload slots]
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

The public production preview has a separate read-only path for general questions. It runs the deterministic `LocalChecklist` on the configured API host, returns official-source links, creates no case row, invokes no hosted provider, and keeps the short thread in browser memory. The fixed fictional case is cached and read-only. This preview behavior is controlled by production configuration and is not a substitute for reviewing a different deployment.

## End-to-end case flow

1. The browser creates a case when the applicant asks a question or adds a document. The API returns a random case token; the browser keeps it in the current tab’s `sessionStorage` and sends it as a bearer token. There is no user account or account-recovery service.
2. Uploads accept PDF, PNG, or JPEG up to 8 MiB each. The browser requires an unchecked notice acknowledgement before sending. The API requires the current notice version and acknowledgement flag before extraction, then stores the version and server timestamp with the encrypted document record. This is not identity verification or proof of statutory consent; multipart bytes have already reached the API before route validation. The API caps the request body and allows two upload requests at a time. PDF text extraction and optional OCR run in the API process. Original bytes are not inserted in the case record; extracted fields, warnings, and provenance are.
   For a document classified as an objection notice, extraction is intentionally narrower: it retains only a printed `OBJnn` code and ignores names, file numbers, and other notice text. The current official list is partial; unreadable or unlisted codes route to the issuing Passport Office.
3. The case profile combines intake documents, explicit applicant confirmations, and document corrections. Intake conflicts remain visible until resolved. Corrections keep the extracted value as provenance.
4. The report evaluates only rules whose source records are verified. Unknown conditions keep a branch partial or unresolved. A field match is a candidate for applicant review; it does not establish the issuer, original-copy status, legal identity, or government acceptance. Adult Fresh Non-ECR comparisons for diploma, nursing, professional-degree, Permanent Immigration Visa, over-three-years-abroad and seaman-with-CDC evidence force manual review and make no qualification, recognition, immigration-status, travel-day, eligibility or acceptance decision. The travel-history group does not replace current-address proof. A limited objection map cites GOV-25 for OBJ02/05/08; separate official text covers show-cause replies, appeals after adverse action, and service grievances.
5. The report compares supported names, dates, and address fields; labels material versus review differences; links to government sources; and shows gaps. A deterministic consultation uses the report and a short conversation history. Direct, source-cited answers cover recurring high-risk topics, including Non-ECR, DOB cutoffs, Tatkaal/name conflicts, minor attendance, address history, objections, service timelines, and differences between applicant-name and parent-name fields. Unsupported questions stay bounded to the current report or ask for clarification; `docs/chat-response-matrix.md` records the response boundaries. Gemini and OrcaRouter are rejected for non-synthetic cases; Ollama can be configured for a local model endpoint.
6. Optional founder preparation remains separate from official requirements. When experiments are unconfigured, the default product includes the approved optional safety notes; an active Flagsmith experiment controls the treatment split. Flagsmith assignment belongs to the synthetic experiment path.

## Requirement engine

`knowledge/requirements.json`, `minor_edges.json`, `reissue_edges.json`, `name_change_routes.json`, `reissue_particular_routes.json`, `tatkaal.json`, and `sources.json` are data-first registries. Each rule identifies its source IDs and qualifiers. `Knowledge.report()` evaluates normalized confirmed facts, gathers source citations, and keeps uncovered cases partial. Name-change and non-name Reissue route cards show cited booklet rows and referenced documents without treating those references as new mandatory-document rules. They do not validate Gazette/publication validity, medical evidence, name linkage, source-record correctness, or acceptance; unclear and combined routes remain manual review. Tatkaal uses direct facts and grouped yes/no/unsure questions to screen the live Passport Seva exclusion list. Positive or unsure answers route to Passport Seva; missing answers remain questions. A selected E.7/E.12 exclusion or unresolved E.8–E.10 route withholds the additional-document count. Only a complete negative self-report on a supported route can show the additional-document count, which is still not an eligibility decision.

The ordinary fresh-minor Normal branch asks about family circumstances, consent, passport validity and spouse-name endorsement, and age-dependent validity. Annexure C and D are not interchangeable. Parent-spouse endorsement and police-verification notes keep the current booklet and FAQ conditions visible, while the Passport Office’s final discretion remains explicit. A separate, narrowly scoped adoption route supports only the selected Normal / Fresh / Minor / adopted by Indian parents / both-parent-consent branch: adopter-parent address proof, DOB from the existing age-dependent rule, Annexure D, and one of the two selected GOV-03 adoption-evidence options. Booklet document 24 appears only when a valid parent passport with spouse name endorsed is present; the advisor's “carry if they possess passports” note remains optional advice. GOV-22 parent attendance is shown separately from Annexure D signatures and does not explain a specific PSK request. Foreign-parent adoption source conflicts and adoption-specific non-consent cases get no adoption checklist and are referred. PatraPilot does not assess citizenship or adoption validity, evidence authenticity, verification mode, or issuance. Other custody, guardianship, citizenship-by-registration/naturalisation, Tatkaal-minor, reissue-minor, and full-validity cases remain outside the supported path unless separately source-verified.

Objection notices use a separate small path: the parser keeps only an `OBJnn` token; applicant corrections remain document-scoped; and deterministic chat maps only OBJ02/05/08 from the partial official code list. Show-cause replies, adverse-action appeals, and service grievances cite separate official records. The original notice body is not placed in the case report or provider context by this feature. An unknown code, multiple candidate codes, or an unreadable code stays unresolved.

Founder experience is represented as optional preparation after the official checklist. It does not convert a personal experience into a mandatory document rule. In particular, the “two photo IDs” appointment experience is not a verified universal rule; it stays case-specific and must be tied to the actual objection or office instruction.

## Data and security boundaries

The `cases` table holds a case ID, a SHA-256 hash of the bearer token, a version, an expiry timestamp, and an authenticated ciphertext envelope for the case JSON. The payload is AES-256-GCM encrypted with a fresh 96-bit nonce and case-ID-bound associated data. Key IDs are stored with ciphertext so deployments can retain prior keys during a managed migration. Production does not create a fallback key: it requires an injected `PATRA_CASE_ENCRYPTION_KEYS` keyring.

On Windows development, a per-database random key is DPAPI-protected for the current user. Other development hosts create a per-database key file with owner-only permissions; do not use that mode for real applicant data. The database uses SQLite WAL, `secure_delete`, expiration cleanup, and checkpointing. A case expires after 30 days without API activity by default; `PATRA_CASE_RETENTION_DAYS` is limited to 1–365. Expired cases are cleaned at startup, at least hourly while the process is running, and on access. The periodic sweep is best-effort and local to one process. Case or document deletion removes the live record, checkpoints the WAL, and clears messages that could quote removed documents. It does not prove that separate backups, host logs, filesystem snapshots, or user exports were erased.

The public production mode blocks all upload request bodies before parsing unless both `PATRA_REAL_DOCUMENTS_ENABLED=1` and `PATRA_PRIVACY_REVIEWED=1`. The built-in fictional case stays read-only; the public API cannot mark arbitrary user-created cases as synthetic. Production also requires managed encryption keys at startup. These are technical gates, not evidence of legal approval. Hosted deployment must use HTTPS and a managed durable data store, secret management, tested backup/key recovery, strict log handling, rate limits, operator access controls, incident response, and a reviewed retention/deletion policy. The current SQLite implementation is single-instance/local and is not ready for serverless or horizontally scaled production.

See [privacy and data handling](privacy-and-data-handling.md) for the full data map and release gates.

## HTTP contract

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
