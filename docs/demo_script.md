# PatraPilot demo and submission checklist

> Historical hackathon submission record. Its interface labels, deadlines, and experiment checklist predate the current chat-first product. For a current local walkthrough, use [product-demo-script.md](product-demo-script.md). The experiment section below is not an active test plan.

## Project description

PatraPilot is an independent Indian passport appointment-preparation workspace. It extracts fields from fictional applications and supporting documents, compares values, and presents a conditional checklist linked to official sources. It helps people organize evidence and questions; passport authorities decide whether a document is accepted or a passport is issued.

## Local demo preflight

Follow the [README setup](../README.md#run-locally) and use the default deterministic provider. The built-in case is generated from two watermarked, text-based PDFs; it does not use OCR or a live model. Before recording:

1. Start the app on loopback, using fictional data only.
2. Open `/api/health`. The expected local demo values are `provider_mode: deterministic`, `knowledge_version: 2026-11-28.3`, `verified_source_count: 15`, and `experiment_mode: unconfigured`.
3. Confirm the browser is showing the same local build and that the synthetic-case banner stays visible during the walkthrough.
4. Do not describe the deterministic consultation as AI, a live Flagsmith assignment, or an experiment result.

## Recording script

Keep the recording within the length allowed by the submission form. The official rules ask for a short video but do not state an exact duration or hosting service; confirm both in the submission flow.

| On screen | Narration |
|---|---|
| Open the intake page and click **Try a fictional case**. | “PatraPilot starts from a passport application and supporting papers, then helps organize details that need review before an appointment.” |
| In **Documents**, show the **Fictional example** label and the side-by-side application and matriculation certificate. Focus on the date-of-birth row: **19 April 2001** versus **20 April 2001**. | “These are watermarked synthetic PDFs. PatraPilot has extracted the two dates and surfaced their one-day difference. It asks the applicant to check the originals instead of guessing which value is right.” |
| Click **Review this difference**. Show both values and the next-step text. Click **View accepted alternatives**. | “The review keeps the source values visible. This button opens the supported checklist options; a listed option or matching upload is not a guarantee that the passport office will accept it.” |
| In **Checklist**, show the date-of-birth group and an official source link. Open one source in a separate browser tab, then return to PatraPilot. | “The checklist is conditional on the known case facts and links to the official source behind the rule. The applicant still needs to check each document’s issuer and other conditions.” |
| Open **Consultation** and ask: **“What should I check first about the birth-date difference before my appointment?”** Show the answer and its source links. Keep the **Checklist mode** label visible. | “This is the default deterministic consultation. It assembles a case-specific answer from the findings and checklist; it is not a live model response.” |
| If the app is not needed for further shots, select **Delete case** and show the case is cleared. | “The demo case can be deleted from the local app when the review is complete.” |

### Optional OCR shot

Only include this shot if a prepared fictional scan and the actual OCR output have been checked in the app. Install `requirements-ocr.txt`, upload the visibly fictional scan, open **Review fields**, and show its read status. If correcting a value, correct only an OCR reading error against the source. Do not edit a genuine disagreement between documents to make the values match. The built-in two-PDF example uses embedded text, not OCR.

## Experiment footage — placeholder until a real run

The Expert treatment is implemented and available in [local fixture mode](../README.md#flagsmith-and-experiment-status). The recorded demo uses the unconfigured baseline. A dashboard test event showed zero received at 6:35 PM IST on 28 November 2026. Live warehouse verification, exposures, independent scoring, and conversion events are pending.

Do not add a dashboard, result chart, winning-variant claim, sample count, or confidence statement until actual live assignment, event delivery, and independent scoring are verified. When that evidence exists, show the real flag and variations, warehouse/metric, frozen rubric, arm counts, invalid sessions, and uncertainty. Label conclusions as synthetic consultation performance, not passport approval, real applicant satisfaction, or objection-rate improvement. A fixture assignment, mock transport, local deterministic smoke, and planned sample size are not experiment evidence.

## Local video preview

A silent 18.33-second, 1280×800 H.264 MP4 preview of the deterministic fictional walkthrough is in the parent workspace outputs folder as `PatraPilot-local-demo.mp4`, outside this source tree. It has been visually reviewed and shows the built-in DOB mismatch, checklist, deterministic consultation, and case deletion. It contains no live Flagsmith evidence. Check the submission form’s video length and hosting rules before deciding whether to add narration or use it in the final submission.

## Submission artifact checklist

- [ ] **Public repository:** `[PENDING — add verified public GitHub URL after publication]`
- [x] **README:** fresh-clone setup, actual Flagsmith use and current status, source coverage, and known limits are present.
- [ ] **Flagsmith evidence:** `[Treatment implemented. Flag and metric created, and warehouse provisioned. Verify live delivery, exposures, and scorer events.]`
- [ ] **Demo video:** `[LOCAL 18.33-second silent preview reviewed; hosted submission video and form length/hosting rules remain unverified]`
- [ ] **Experiment record:** `[NO LIVE RESULT — add actual counts, invalid runs, uncertainty, and frozen scoring method only after a verified run]`
- [ ] **Registration and form:** `[NOT VERIFIED — check every team member and required form fields in the authenticated submission flow]`
- [ ] **Prior work disclosure:** describe existing work accurately and confirm the team can explain the submitted code.
- [ ] **Final safety check:** use synthetic materials; remove secrets, real applicant data, local databases, mock results, and unverified claims. `[Latest local pattern scan found no provider-key, structured government-ID, email, or phone pattern and no .env/SQLite file; unapproved first-person case notes still need human review before public release]`
- [ ] **Deadline:** submit by **29 November 2026, 8:00 PM IST** and retain the confirmation. Recheck the official schedule before submitting.

The public repository, hosted submission video, live experiment evidence, and submission confirmation are not present in this workspace. See [competition.md](competition.md) for the official requirements and current readiness snapshot.
