# Current local product walkthrough

**Updated:** 6 December 2026  
**Purpose:** Record a concise, truthful walkthrough of the current chat-first local product.

This is a walkthrough script, not a recorded video. It describes the local deterministic build. There is no active Flagsmith experiment or current public deployment.

## Before recording

1. Follow [the local setup instructions](../README.md#run-locally), use a disposable database, and open the app on loopback.
2. Confirm `/api/health` reports `provider_mode: deterministic`, `knowledge_version: 2026-12-06.3`, `verified_source_count: 23`, and `experiment_mode: unconfigured`.
3. Use only the built-in watermarked fictional PDFs. Do not record real applicant documents, identifiers, provider keys, or a live Flagsmith dashboard.
4. Describe the built-in consultation as deterministic and source-grounded; do not call it a live AI response or claim a passport-office outcome.

## Two-minute walkthrough

| Show | Say |
|---|---|
| Open the welcome screen. Let the folio travel across the globe and the route line flow into the chat. Select **What does Non-ECR status mean?** | “The folio and line carry the welcome into the conversation, then the chat gives you useful starting questions right away. A new applicant may not know what Non-ECR means, so PatraPilot explains it in plain language, separates the passport marking from category-based eligibility, and links the official sources.” |
| After the welcome settles, choose **Walk through a sample case**. Show the fixed read-only case and its two document records. | “The sample action stays available in the chat after the opening animation. This fictional case has two different birth dates. PatraPilot keeps the extracted values tied to their document origins and asks the applicant to check the originals rather than deciding which record is correct.” |
| Ask **What should I check first about the birth-date difference?** Show the answer, sources, and the relevant checklist group. | “The answer uses the current case, narrows to the date-of-birth issue, and points to the official checklist. A possible document match is only for review; it is not a promise of acceptance.” |
| Ask **My 10th certificate omits my middle name. Is a Gazette always required?** Show the answer and official source links. | “The chat distinguishes the name the applicant wants printed from differences among records. It explains the booklet and Manual examples, but does not turn a mismatch into a mandatory Gazette or decide the route.” |
| Expand the case rail's optional preparation section if the synthetic case has an applicable recommendation. | “Founder experience appears as optional PatraPilot preparation. It does not change the official checklist or make the recommendation mandatory.” |
| Show the final authority note and, if desired, delete the fictional case. | “Passport authorities decide which documents they accept and whether a passport is issued. The local case can be deleted when the review is complete.” |

## Claims to avoid

- Do not claim exhaustive national or regional passport-rule coverage, 100% accuracy, or a predicted approval rate.
- Do not describe the 10,000-profile deterministic matrix or the synthetic document stress run as accuracy measurements.
- Do not claim OCR reads every file perfectly; show the field-review and unreadable states if discussing OCR.
- Do not describe this local single-instance SQLite preview as production-ready multi-user hosting or as legally certified.
- Do not claim a live model, live A/B result, or Flagsmith event delivery in the deterministic local walkthrough.

The currently recorded feature and release limits are in [BUILD_STATUS.md](../BUILD_STATUS.md), [privacy and data handling](privacy-and-data-handling.md), and [the chat response evidence matrix](chat-response-matrix.md).
