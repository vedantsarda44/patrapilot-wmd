# Chat response evidence matrix

**Updated:** 5 December 2026  
**Purpose:** Keep the default deterministic chat useful on recurring passport questions without turning incomplete coverage into a rule.

The chat answers a small set of recurring questions directly, cites only registered official sources, and keeps founder advice separate under **Optional preparation from PatraPilot**. A source ID is evidence for the exact statement listed below; it does not authorize broader inference. The product does not make passport issuance or acceptance decisions.

| Applicant question | Expected response boundary | Sources | Regression coverage |
|---|---|---|---|
| What does Non-ECR mean? | Define the status and distinguish a passport's ECR marking from category-based Non-ECR qualification. Do not confirm qualification from a self-report alone. | GOV-09, GOV-21 | `test_non_ecr_status_is_answered_directly_with_official_sources_and_case_context` |
| Which documents prove Non-ECR eligibility? | Summarize the official category routes and selected examples, link the complete current table, preserve category-specific qualifiers, and do not treat the applicant's form claim as proof. | GOV-09, GOV-21 | `test_non_ecr_document_question_lists_official_routes_without_verifying_the_claim` |
| Is a birth certificate mandatory for everyone born after 2000? | State the official 1 October 2023 cutoff and listed pre-cutoff alternatives; disclose the broad 1989 wording still shown in the application FAQ and reconcile it to the current DOB table and 2025 amendment; keep any experience-derived birth-record backup visibly optional. | GOV-07, GOV-08, GOV-11 | `test_birth_certificate_faq_uses_the_exact_official_dob_cutoff`, `test_birth_certificate_faq_keeps_founder_backup_separate_and_optional` |
| Does a signed Annexure D replace parent attendance? | Use the case's source-linked minor attendance clause; keep declaration, attendance and police-verification questions distinct. | GOV-22, GOV-23 | `test_annexure_d_chat_answer_uses_the_case_attendance_clause_verbatim`, `test_minor_police_verification_chat_answer_uses_only_the_case_clause` |
| Do all minors need two official photo IDs? | Do not generalize one appointment experience. Explain that the checked ordinary-minor sources do not establish a universal rule, while the Manual's exact two-photo-ID wording is limited to a Tatkaal damaged-passport reissue where the photo is beyond clear recognition. Ask what each requested record must prove. | GOV-02, GOV-20, GOV-22 | `test_minor_two_photo_id_question_does_not_turn_anecdote_into_a_universal_rule` |
| Why were both parents asked to attend when Annexure D was signed? | Keep the Annexure D signatures, physical-attendance statement, spouse-name endorsement, parent-passport originals and police-verification conditions separate. Do not infer the reason for an individual appointment or decode “NRD.” | GOV-02, GOV-22 | `test_minor_annexure_d_attendance_and_parent_passport_police_verification_stay_distinct` |
| Must Indian bills cover the previous 12 months? | Separate present-address proof from places of stay entered for the previous year; do not invent a year-long utility-bill rule or accept travel tickets as substitute proof. | GOV-02, GOV-06 | `test_recent_move_address_timeline_faq_distinguishes_current_proof_from_history` |
| Does a middle name have to appear, or may I omit one from a record? | Explain the booklet's intended-full-name and initial instructions and the Manual's limited examples. Do not label an omission a harmless format change, a formal name change, or a Gazette requirement automatically. Ask whether the passport name itself should change. | GOV-02, GOV-20 | `test_name_part_faq_distinguishes_formatting_from_a_change_without_inventing_gazette_rule` |
| My father's name differs across school/Aadhaar records; is that my name change? | Separate applicant and parent fields. Do not identify which record is correct or infer that a Gazette is necessary/sufficient. | GOV-02 | `test_parent_name_difference_is_not_misclassified_as_applicant_name_change` |
| Can I use Tatkaal for this name change? | Preserve the conflict between the dated GOV-05 portal capture, booklet and Manual; request exact change details and Passport Office confirmation. Do not infer Tatkaal eligibility from a row card. | GOV-02, GOV-05, GOV-20 | `test_tatkaal_name_change_faq_exposes_the_official_source_conflict` |
| What does OBJ05 say? | State only the currently captured clarification action; do not prescribe a universal Gazette or evidence set. Unknown codes remain unresolved. | GOV-25 | `test_obj05_does_not_invent_a_gazette_or_fixed_evidence_package`, `test_unknown_objection_code_is_referred_without_guessing` |
| How long will processing take? | Quote only the July 2026 Citizen Charter's conditional service standards; state they exclude PV where applicable and are not delivery guarantees. | GOV-28 | `test_passport_service_timeline_faq_uses_conditional_charter_standards` |

## Safety invariants

- A response FAQ does not add or remove a requirement group, select an eligibility branch, or validate an upload.
- Experience-derived recommendations remain optional and separately labeled. Exact wording for a future experiment treatment is pending founder review.
- If a specific case hinges on an unverified condition, the response preserves uncertainty and points to Passport Seva or the jurisdictional office.
- The current test bank contains scenario-focused regression examples, not a representative or expert-adjudicated measure of national accuracy.
