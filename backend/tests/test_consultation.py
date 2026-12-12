from pathlib import Path
import json
from datetime import date

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app.consultation import Gemini, LocalChecklist, OrcaRouter, ProviderError, SYSTEM, provider_from_env
from backend.app.main import create_app
from backend.app.knowledge import Knowledge


def empty_report():
    return {"profile": {"name": {"value": "Synthetic Applicant"}}, "requirements": [], "questions": [],
            "eligibility": [], "findings": [], "coverage_gaps": [], "days_to_appointment": None,
            "appointment": [], "recommendations": []}


def objection_report(code=None, *, ambiguous=False, correction=None):
    document = {"id": "synthetic-notice-1", "type": "objection_notice", "fields": {}, "corrections": {}}
    if code is not None:
        document["fields"]["objection_code"] = {"value": code, "ambiguous": ambiguous}
    if correction is not None:
        document["corrections"]["objection_code"] = correction
    knowledge = Knowledge(Path(__file__).resolve().parents[2] / "knowledge")
    return knowledge.report({"confirmed": {}, "documents": [document], "messages": []}, date(2026, 12, 4))


def test_hosted_model_prompt_does_not_treat_source_ids_as_source_content():
    normalized = " ".join(SYSTEM.split())
    assert "a source ID or link is only an identifier" in normalized
    assert "Name or describe an accepted document only when that option and its qualifier" in normalized
    assert 'Reserve "must", "mandatory", and "required" for official requirements' in normalized
    assert "do not guess" in SYSTEM
    assert "Do not open with generic pleasantries or acknowledgments" in normalized
    assert "point to the relevant checklist section" in normalized


def test_gemini_receives_case_evidence_boundary_and_only_cites_available_sources():
    report = empty_report()
    report["requirements"] = [{
        "label": "Date-of-birth proof", "status": "required", "operator": "any", "minimum": 1,
        "note": "Use one qualifying proof category for this case.", "source_ids": ["GOV-07"],
        "options": [{"label": "One qualifying document", "qualifier": "Exact source conditions apply", "uploads": []}],
    }]
    captured = {}

    def respond(request):
        captured["payload"] = json.loads(request.content)
        output = json.dumps({"answer": "Check the recorded dates against the original records.",
                             "source_ids": ["GOV-07"]})
        return httpx.Response(200, json={"modelVersion": "gemini-3.1-flash-lite",
                                         "candidates": [{"finishReason": "STOP",
                                                         "content": {"parts": [{"text": output}]}}],
                                         "usageMetadata": {}})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        result = Gemini("gemini-3.1-flash-lite", "test-key", client=client).consult(
            report, [], "My documents show different dates. What should I do?"
        )

    system_instruction = captured["payload"]["systemInstruction"]["parts"][0]["text"]
    context = json.loads(captured["payload"]["contents"][-1]["parts"][0]["text"])
    assert "a source ID or link is only an identifier" in " ".join(system_instruction.split())
    assert context["case_data"]["official_requirements"][0]["options"][0]["label"] == "One qualifying document"
    assert result["source_ids"] == ["GOV-07"]


def test_checklist_followup_uses_the_last_topic_and_current_case():
    report = empty_report()
    report["requirements"] = [
        {"purpose": "present_address", "label": "Proof of address", "status": "no_matching_upload",
         "note": "Review a listed proof for the current address.", "source_ids": ["GOV-06"], "options": []},
        {"purpose": "date_of_birth", "label": "Proof of date of birth", "status": "review_uploads",
         "note": "Check the original document.", "source_ids": ["GOV-08"], "options": []},
    ]
    history = [{"role": "user", "content": "What about my date of birth?"}]

    result = LocalChecklist().consult(report, history, "What should I bring?")

    assert "Proof of date of birth" in result["answer"]
    assert "Proof of address" not in result["answer"]
    assert result["source_ids"] == ["GOV-08"]


@pytest.mark.parametrize(("operator", "expected_next_step"), [
    ("any", "Open Checklist to choose an option and review its conditions."),
    ("all", "Use the full set shown in Checklist."),
])
def test_checklist_reply_is_action_led_without_relisting_all_document_options(operator, expected_next_step):
    report = empty_report()
    option_labels = ["Synthetic address record one", "Synthetic address record two", "Synthetic address record three"]
    report["requirements"] = [{
        "purpose": "present_address", "label": "Proof of present address", "status": "required",
        "operator": operator, "note": "Use documents that show the current address.", "source_ids": ["GOV-06"],
        "options": [{"label": label} for label in option_labels],
    }]

    result = LocalChecklist().consult(report, [], "Which documents should I bring for my current address?")

    assert result["answer"].startswith("Start with Proof of present address.")
    assert expected_next_step in result["answer"]
    assert all(label not in result["answer"] for label in option_labels)
    assert len(result["answer"].split()) <= 30
    assert result["source_ids"] == ["GOV-06"]


def test_checklist_greeting_asks_what_the_user_needs():
    result = LocalChecklist().consult(empty_report(), [], "Hey!")

    assert result["answer"].startswith("Hi! What are you trying to check?")
    assert len(result["answer"].split()) <= 20
    assert result["source_ids"] == []


def test_non_ecr_status_is_answered_directly_with_official_sources_and_case_context():
    report = empty_report()
    report["profile"]["non_ecr"] = {"value": "yes", "status": "user_provided"}
    report["requirements"] = [{"purpose": "present_address", "label": "Proof of address",
                                "status": "no_matching_upload", "note": "Add address evidence.",
                                "source_ids": ["GOV-06"], "options": []}]

    result = LocalChecklist().consult(report, [], "What is non-ECR status?")
    citations = Knowledge(Path(__file__).resolve().parents[2] / "knowledge").citations(result["source_ids"])

    assert result["answer"].startswith("Non-ECR means Emigration Check Not Required.")
    assert "when no ECR status is printed on the last page" in result["answer"]
    assert "Qualification is separate" in result["answer"]
    assert "Your case records Non-ECR as Yes" in result["answer"]
    assert "Proof of address" not in result["answer"]
    assert len(result["answer"].split()) <= 65
    assert result["source_ids"] == ["GOV-21", "GOV-09"]
    assert {source["id"] for source in citations} == {"GOV-21", "GOV-09"}
    assert all(source["url"].startswith(("https://www.passportindia.gov.in/", "https://services1.passportindia.gov.in/"))
               for source in citations)


def test_minor_two_photo_id_question_does_not_turn_anecdote_into_a_universal_rule():
    result = LocalChecklist().consult(empty_report(), [], "Do all minors need two official photo IDs?")
    citations = Knowledge(Path(__file__).resolve().parents[2] / "knowledge").citations(result["source_ids"])

    assert "do not set a universal two-photo-ID rule" in result["answer"]
    assert "Tatkaal reissue when a damaged-passport photo is beyond clear recognition" in result["answer"]
    assert "not the ordinary fresh-minor route" in result["answer"]
    assert "ask what each must show" in result["answer"]
    assert len(result["answer"].split()) <= 100
    assert result["source_ids"] == ["GOV-02", "GOV-20", "GOV-22"]
    assert {source["id"] for source in citations} == {"GOV-02", "GOV-20", "GOV-22"}


def test_minor_annexure_d_attendance_and_parent_passport_police_verification_stay_distinct():
    result = LocalChecklist().consult(
        empty_report(), [],
        "We signed Annexure D, but both parents were asked to attend because one has no passport. Is it NRD?",
    )
    citations = Knowledge(Path(__file__).resolve().parents[2] / "knowledge").citations(result["source_ids"])

    assert "Annexure D and attendance are separate" in result["answer"]
    assert "valid parent passport with the spouse name endorsed" in result["answer"]
    assert "provide a marriage certificate" in result["answer"]
    assert "issuance follows police verification" in result["answer"]
    assert "do not explain why the office asked both parents" in result["answer"]
    assert "what 'NRD' means" in result["answer"]
    assert len(result["answer"].split()) <= 130
    assert result["source_ids"] == ["GOV-02", "GOV-22"]
    assert {source["id"] for source in citations} == {"GOV-02", "GOV-22"}


def test_minor_present_address_question_does_not_route_to_attendance_faq():
    result = LocalChecklist().consult(
        empty_report(), [], "Does a minor need present-address proof in a parent's name?",
    )

    assert "physical attendance separately" not in result["answer"]
    assert "why the office asked both parents" not in result["answer"]


@pytest.mark.parametrize("question", [
    "Do I need proof that I lived in India for 12 months before applying?",
    "Does my electricity bill have to cover the past year after I move?",
    "What address proof should I show for places I stayed during the previous year?",
])
def test_recent_move_address_timeline_faq_distinguishes_current_proof_from_history(question):
    result = LocalChecklist().consult(empty_report(), [], question)
    citations = Knowledge(Path(__file__).resolve().parents[2] / "knowledge").citations(result["source_ids"])

    assert "proof of your present address, however long you have lived there" in result["answer"]
    assert "every place you stayed during the previous year" in result["answer"]
    assert "does not say you must have lived in India for all 12 months" in result["answer"]
    assert "ask which dated records it wants" in result["answer"]
    assert len(result["answer"].split()) <= 70
    assert "Optional preparation from PatraPilot" not in result["answer"]
    assert result["source_ids"] == ["GOV-02", "GOV-06"]
    assert {source["id"] for source in citations} == {"GOV-02", "GOV-06"}


@pytest.mark.parametrize("question", [
    "Can a flight ticket prove where I lived in India?",
    "Does a visa or permit prove my address during the previous year?",
    "Can entry and exit stamps help explain where I stayed after returning from abroad?",
])
def test_travel_records_are_optional_context_not_residence_proof(question):
    result = LocalChecklist().consult(empty_report(), [], question)

    assert "proof of your present address, however long you have lived there" in result["answer"]
    assert "Optional preparation from PatraPilot" in result["answer"]
    assert "These records do not show where you lived" in result["answer"]
    assert "not a general passport requirement" in result["answer"]
    assert "a replacement for current-address proof" in result["answer"]
    assert len(result["answer"].split()) <= 150
    assert result["source_ids"] == ["GOV-02", "GOV-06"]


def test_general_current_address_question_does_not_trigger_the_year_timeline_faq():
    result = LocalChecklist().consult(empty_report(), [], "What proof of my current address do I need?")

    assert "previous year" not in result["answer"]
    assert result["source_ids"] != ["GOV-02", "GOV-06"]


@pytest.mark.parametrize(("question", "expected"), [
    ("How long does a fresh passport take?", "up to 30 working days after complete documents are received, excluding police verification"),
    ("How long for passport reissue when PV is required?", "up to 30 when it is required; both exclude the verification period"),
    ("How long does a Tatkal passport take?", "up to 3 working days"),
    ("What is the passport application processing time?", "Which route are you asking about?"),
    ("How long does police verification itself take for a passport?", "gives no separate duration for verification itself"),
])
def test_passport_service_timeline_faq_uses_conditional_charter_standards(question, expected):
    result = LocalChecklist().consult(empty_report(), [], question)
    citations = Knowledge(Path(__file__).resolve().parents[2] / "knowledge").citations(result["source_ids"])

    assert expected in result["answer"]
    assert ("not a delivery guarantee" in result["answer"]
            or "not delivery guarantees" in result["answer"]
            or "gives no separate duration for verification itself" in result["answer"])
    assert result["source_ids"] == ["GOV-28"]
    assert {source["id"] for source in citations} == {"GOV-28"}


def test_passport_validity_question_does_not_trigger_processing_time_faq():
    result = LocalChecklist().consult(empty_report(), [], "How long is a passport valid?")

    assert "working days" not in result["answer"]
    assert result["source_ids"] != ["GOV-28"]


def test_orcarouter_answers_passport_processing_time_without_a_provider_request():
    def unexpected_request(_request):
        pytest.fail("A source-backed service timeline FAQ should not call a model provider.")

    with httpx.Client(transport=httpx.MockTransport(unexpected_request)) as client:
        result = OrcaRouter("test-only-key", client).consult(empty_report(), [], "How long does Tatkal take?")

    assert result["mode"] == "orcarouter"
    assert "up to 3 working days" in result["answer"]
    assert "if you are eligible" in result["answer"]
    assert result["source_ids"] == ["GOV-28"]


def test_orcarouter_answers_address_timeline_faq_without_a_provider_request():
    def unexpected_request(_request):
        pytest.fail("A direct official address-history FAQ should not call a model provider.")

    with httpx.Client(transport=httpx.MockTransport(unexpected_request)) as client:
        result = OrcaRouter("test-only-key", client).consult(
            empty_report(), [], "Can a flight ticket prove I lived in India for the last 12 months?"
        )

    assert result["mode"] == "orcarouter"
    assert "Optional preparation from PatraPilot" in result["answer"]
    assert "These records do not show where you lived" in result["answer"]
    assert "Ask which dates and records the office wants" in result["answer"]
    assert result["source_ids"] == ["GOV-02", "GOV-06"]


@pytest.mark.parametrize("question", [
    "Do people born after 2000 need a birth certificate?",
    "I was born in 2001; must I furnish a birth certificate?",
    "Does a person born on 1 October 2023 have to use only the birth certificate?",
])
def test_birth_certificate_faq_uses_the_exact_official_dob_cutoff(question):
    result = LocalChecklist().consult(empty_report(), [], question)
    citations = Knowledge(Path(__file__).resolve().parents[2] / "knowledge").citations(result["source_ids"])

    assert "The DOB cutoff is 1 October 2023" in result["answer"]
    assert "not a broad 'born after 2000' cutoff" in result["answer"]
    assert "one of seven listed proof categories may be used" in result["answer"]
    assert "On or after 1 October 2023, the specified birth certificate is required" in result["answer"]
    assert "FAQ still asks about applicants born on or after 26 January 1989" in result["answer"]
    assert "does not reflect the later 2025 amendment" in result["answer"]
    assert "does not decide a Tatkaal route or name-change question" in result["answer"]
    assert result["source_ids"] == ["GOV-07", "GOV-08", "GOV-11"]
    assert {source["id"] for source in citations} == {"GOV-07", "GOV-08", "GOV-11"}


def test_birth_certificate_faq_keeps_founder_backup_separate_and_optional():
    report = empty_report()
    report["recommendations"] = [{
        "id": "birth-record-backup",
        "title": "Consider an available birth certificate as optional backup",
        "recommendation": "The founder has seen offices ask for a birth record; this is not a national rule.",
        "topic": "birth",
        "classification": "patrapilot_recommendation",
    }]

    result = LocalChecklist().consult(
        report, [], "Is a birth certificate mandatory for everyone born after 2000?"
    )

    assert "not a broad 'born after 2000' cutoff" in result["answer"]
    assert "Optional preparation from PatraPilot" in result["answer"]
    assert "not a national rule" in result["answer"]
    assert result["answer"].index("Optional preparation from PatraPilot") > result["answer"].index(
        "Before that date"
    )
    assert result["source_ids"] == ["GOV-07", "GOV-08", "GOV-11"]


def test_orcarouter_answers_birth_certificate_rule_without_a_provider_request():
    def unexpected_request(_request):
        pytest.fail("A direct official DOB-rule answer should not call a model provider.")

    report = empty_report()
    report["recommendations"] = [{
        "id": "birth-record-backup",
        "title": "Consider an available birth certificate as optional backup",
        "recommendation": "The founder has seen offices ask for a birth record; this is not a national rule.",
        "topic": "birth",
        "classification": "patrapilot_recommendation",
    }]
    with httpx.Client(transport=httpx.MockTransport(unexpected_request)) as client:
        result = OrcaRouter("test-only-key", client).consult(
            report, [], "I was born in 2004. Can I avoid furnishing the birth certificate in Tatkaal?"
        )

    assert result["mode"] == "orcarouter"
    assert "The DOB cutoff is 1 October 2023" in result["answer"]
    assert "not a broad 'born after 2000' cutoff" in result["answer"]
    assert "Optional preparation from PatraPilot" in result["answer"]
    assert result["source_ids"] == ["GOV-07", "GOV-08", "GOV-11"]


def test_question_without_birth_certificate_requirement_intent_does_not_trigger_dob_faq():
    result = LocalChecklist().consult(empty_report(), [], "What fields appear on a birth certificate?")

    assert "The DOB cutoff is 1 October 2023" not in result["answer"]
    assert result["source_ids"] != ["GOV-07", "GOV-08", "GOV-11"]


@pytest.mark.parametrize("question", [
    "My 10th certificate omits my middle name. What should I do?",
    "Is a middle name mandatory on the passport?",
    "Can I leave out my middle name if Aadhaar has it?",
])
def test_name_part_faq_distinguishes_formatting_from_a_change_without_inventing_gazette_rule(question):
    report = empty_report()
    report["requirements"] = [{"label": "Unrelated proof", "source_ids": ["GOV-06"]}]

    result = LocalChecklist().consult(report, [], question)
    citations = Knowledge(Path(__file__).resolve().parents[2] / "knowledge").citations(result["source_ids"])

    assert "full name as you want it printed" in result["answer"]
    assert "without adding or deleting words" in result["answer"]
    assert "do not resolve an omitted middle name or establish that a Gazette is required" in result["answer"]
    assert "Passport Office decides acceptance" in result["answer"]
    assert "Unrelated proof" not in result["answer"]
    assert result["source_ids"] == ["GOV-02", "GOV-20"]
    assert {source["id"] for source in citations} == {"GOV-02", "GOV-20"}


def test_parent_name_difference_is_not_misclassified_as_applicant_name_change():
    result = LocalChecklist().consult(
        empty_report(), [], "My father's name is different on my 10th certificate and Aadhaar."
    )
    citations = Knowledge(Path(__file__).resolve().parents[2] / "knowledge").citations(result["source_ids"])

    assert "applicant's name and a parent's name are separate fields" in result["answer"]
    assert "a difference in school or Aadhaar records does not by itself mean you are requesting that change" in result["answer"]
    assert "cannot verify the relationship" in result["answer"]
    assert "Gazette is necessary or sufficient" in result["answer"]
    assert result["source_ids"] == ["GOV-02"]
    assert {source["id"] for source in citations} == {"GOV-02"}


def test_name_difference_faq_keeps_founder_precaution_separate_and_optional():
    report = empty_report()
    report["recommendations"] = [{
        "id": "applicant-name-backup",
        "title": "Compare the name you want printed",
        "recommendation": "Keep differences visible and ask which route applies.",
        "topic": "name",
        "classification": "patrapilot_recommendation",
    }]

    result = LocalChecklist().consult(report, [], "My school record leaves out my middle name.")

    assert "Optional preparation from PatraPilot" in result["answer"]
    assert "Keep differences visible" in result["answer"]
    assert result["source_ids"] == ["GOV-02", "GOV-20"]


@pytest.mark.parametrize("question", [
    "Can I change my middle name under Tatkaal?",
    "Is Tatkaal allowed if I change my name after marriage?",
])
def test_tatkaal_name_change_faq_exposes_the_official_source_conflict(question):
    result = LocalChecklist().consult(empty_report(), [], question)
    citations = Knowledge(Path(__file__).resolve().parents[2] / "knowledge").citations(result["source_ids"])

    assert "current Tatkaal page lists 'Any change in name' as ineligible" in result["answer"]
    assert "booklet shows specific name-related rows" in result["answer"]
    assert "I can't confirm yours" in result["answer"]
    assert "which name parts you want changed" in result["answer"]
    assert "omitting a birth record does not settle Tatkaal eligibility" in result["answer"]
    assert result["source_ids"] == ["GOV-02", "GOV-05", "GOV-20"]
    assert {source["id"] for source in citations} == {"GOV-02", "GOV-05", "GOV-20"}


def test_orcarouter_answers_tatkaal_name_conflict_without_a_provider_request():
    def unexpected_request(_request):
        pytest.fail("A direct Tatkaal name-change source conflict must not call a model provider.")

    with httpx.Client(transport=httpx.MockTransport(unexpected_request)) as client:
        result = OrcaRouter("test-only-key", client).consult(
            empty_report(), [], "Can I skip the birth certificate to get a Tatkaal passport for a name change?"
        )

    assert result["mode"] == "orcarouter"
    assert "omitting a birth record does not settle Tatkaal eligibility" in result["answer"]
    assert result["source_ids"] == ["GOV-02", "GOV-05", "GOV-20"]


def test_tatkaal_speed_question_does_not_trigger_the_name_change_faq():
    result = LocalChecklist().consult(empty_report(), [], "Is Tatkaal faster than Normal?")

    assert "Any change in name" not in result["answer"]
    assert result["source_ids"] != ["GOV-02", "GOV-05", "GOV-20"]


def test_annexure_d_chat_answer_uses_the_case_attendance_clause_verbatim():
    report = empty_report()
    report["appointment"] = [{
        "text": "Passport Seva's minor page says both parents, or one parent carrying both parents' passports, shall be present. Annexure D is described separately.",
        "source_ids": ["GOV-22"],
    }]

    result = LocalChecklist().consult(report, [], "Does a signed Annexure D replace both parents attending?")

    assert result["answer"] == report["appointment"][0]["text"]
    assert result["source_ids"] == ["GOV-22"]


def test_minor_police_verification_chat_answer_uses_only_the_case_clause():
    report = empty_report()
    report["appointment"] = [{
        "text": "For this conditional case, police verification is generally not required if the listed parent-passport and Annexure D conditions are met; the Passport Office decides the mode.",
        "source_ids": ["GOV-23"],
    }]

    result = LocalChecklist().consult(report, [], "Does this mean police verification is not required?")

    assert result["answer"] == report["appointment"][0]["text"]
    assert result["source_ids"] == ["GOV-23"]


def test_non_ecr_eligibility_does_not_treat_a_class_10_claim_as_verified():
    report = empty_report()
    report["profile"].update({
        "non_ecr": {"value": "yes", "status": "user_provided"},
        "non_ecr_basis": {"value": "education", "status": "user_provided"},
    })

    result = LocalChecklist().consult(report, [], "I took the Class 10 exam; am I eligible for Non-ECR?")

    assert result["answer"].startswith("For the education route, check for matriculation or higher")
    assert "Matriculation or Higher Educational Pass Certificate" in result["answer"]
    assert "Sitting or passing Class 10 alone does not show that certificate is present" in result["answer"]
    assert "case records education as the Non-ECR basis" in result["answer"]
    assert result["source_ids"] == ["GOV-21", "GOV-09"]


def test_non_ecr_document_question_lists_official_routes_without_verifying_the_claim():
    report = empty_report()
    report["profile"].update({
        "non_ecr": {"value": "yes", "status": "user_provided"},
        "non_ecr_basis": {"value": "education", "status": "user_provided"},
    })

    result = LocalChecklist().consult(report, [], "Which documents prove Non-ECR eligibility?")

    assert result["answer"].startswith("Non-ECR depends on the category.")
    assert "recognized-Board matriculation or higher education" in result["answer"]
    assert "after turning 18, a reissue needs proof of an eligible Non-ECR category or ECR applies" in result["answer"]
    assert "Advance tax alone is not enough" in result["answer"]
    assert "NIL income-tax return does not qualify" in result["answer"]
    assert "Check Passport Seva's linked table for exact conditions" in result["answer"]
    assert "form answer does not verify eligibility" in result["answer"]
    assert "case records education as the Non-ECR basis" in result["answer"]
    assert len(result["answer"].split()) < 180
    assert result["source_ids"] == ["GOV-21", "GOV-09"]


@pytest.mark.parametrize("question", [
    "I am 50 years old; can I use the age route for Non-ECR?",
    "What documents are needed for Non-ECR over 50?",
    "What Non-ECR proof do I need if I am above age 50?",
])
def test_non_ecr_age_over_50_question_explains_source_and_conservative_intake_cutoff(question):
    result = LocalChecklist().consult(empty_report(), [], question)

    assert result["answer"].startswith("Passport Seva lists the category as 'all persons above the age of 50 years.'")
    assert "authorized birth certificate" in result["answer"]
    assert "recognized-Board certificate" in result["answer"]
    assert "completed age 51+" in result["answer"]
    assert "not a Passport Seva rule" in result["answer"]
    assert "does not verify eligibility or promise acceptance" in result["answer"]
    assert result["source_ids"] == ["GOV-21", "GOV-09"]


def test_non_ecr_age_followup_inherits_the_previous_non_ecr_topic():
    history = [{"role": "user", "content": "I am checking Non-ECR eligibility."}]

    result = LocalChecklist().consult(empty_report(), history, "What proof do I need if I am above age 50?")

    assert "all persons above the age of 50 years" in result["answer"]
    assert "authorized birth certificate" in result["answer"]
    assert result["source_ids"] == ["GOV-21", "GOV-09"]


def test_ecr_change_question_uses_the_official_reissue_route():
    result = LocalChecklist().consult(empty_report(), [], "How do I change ECR status on my passport?")

    assert result["answer"].startswith("To change ECR status, Passport Seva says to apply for reissue")
    assert "at a PSK or POPSK of your choice" in result["answer"]
    assert "does not confirm qualification or guarantee issuance" in result["answer"]
    assert result["source_ids"] == ["GOV-21", "GOV-09"]


def test_mixed_ecr_change_and_documents_question_leads_with_the_reissue_route():
    result = LocalChecklist().consult(empty_report(), [], "How do I remove ECR and what documents are needed?")

    assert result["answer"].startswith("To change ECR status, Passport Seva says to apply for reissue")
    assert "documents depend on the Non-ECR category you claim" in result["answer"]
    assert result["source_ids"] == ["GOV-21", "GOV-09"]


def test_renewal_checklist_question_is_not_answered_as_a_standalone_ecr_faq():
    report = empty_report()
    report["requirements"] = [{"purpose": "present_address", "label": "Proof of address",
                                "status": "no_matching_upload", "note": "Add address evidence.",
                                "source_ids": ["GOV-06"], "options": []}]

    result = LocalChecklist().consult(report, [], "What documents do I need for my renewal, including Non-ECR?")

    assert "Non-ECR means Emigration Check Not Required" not in result["answer"]
    assert "Proof of address" in result["answer"]


def test_orcarouter_answers_non_ecr_faq_without_making_a_provider_request():
    def unexpected_request(_request):
        pytest.fail("A direct official FAQ answer should not call the configured provider.")

    with httpx.Client(transport=httpx.MockTransport(unexpected_request)) as client:
        result = OrcaRouter("test-only-key", client).consult(empty_report(), [], "What does Non-ECR mean?")

    assert result["mode"] == "orcarouter"
    assert result["answer"].startswith("Non-ECR means Emigration Check Not Required.")
    assert result["source_ids"] == ["GOV-21", "GOV-09"]


def test_orcarouter_uses_only_the_pinned_free_model_and_validates_reply():
    requests = []

    def reply(request):
        requests.append(request)
        if request.method == "GET":
            assert request.url.params["id"] == "receipt-1"
            return httpx.Response(200, json={"data": {"model": OrcaRouter.model, "total_cost": 0,
                                                        "cost_currency": "USD"}})
        return httpx.Response(200, headers={"X-Orca-Request-Id": "receipt-1"}, json={
            "model": OrcaRouter.model, "choices": [{
                "finish_reason": "stop",
                "message": {"content": '{"answer":"Check the official checklist.","source_ids":[]}'},
            }], "usage": {"prompt_tokens": 19, "completion_tokens": 8}})

    with httpx.Client(transport=httpx.MockTransport(reply)) as client:
        result = OrcaRouter("test-only-key", client).consult(empty_report(), [], "What should I check?")

    assert result["mode"] == "orcarouter"
    assert result["model"] == "deepseek/deepseek-v4.1-flash-free"
    assert result["answer"] == "Check the official checklist."
    assert result["source_ids"] == []
    assert result["usage"]["input_tokens"] == 19
    assert result["usage"]["output_tokens"] == 8
    assert result["usage"]["cost_usd"] == 0
    assert len(requests) == 2
    assert requests[0].url == "https://api.orcarouter.ai/v1/chat/completions"
    assert requests[0].headers["authorization"] == "Bearer test-only-key"
    assert requests[0].headers["x-orcarouter-include-cost"] == "true"
    body = requests[0].read().decode("utf-8")
    assert '"model":"deepseek/deepseek-v4.1-flash-free"' in body
    assert '"stream":' not in body
    assert '"response_format":' not in body
    assert "Synthetic Applicant" in body
    request_payload = json.loads(body)
    submitted_context = json.loads(request_payload["messages"][-1]["content"])
    assert "documents" not in submitted_context["case_data"]
    assert requests[1].url.path == "/v1/generation"
    assert requests[1].headers["authorization"] == "Bearer test-only-key"


@pytest.mark.parametrize(("response", "error"), [
    (["malformed root"], "invalid reply"),
    ({"model": OrcaRouter.model, "choices": [{"finish_reason": "length", "message": {"content": "{}"}}]},
     "did not complete"),
    ({"model": OrcaRouter.model, "choices": [{"finish_reason": "stop", "message": {"content": "not json"}}]},
     "invalid reply"),
    ({"model": "deepseek/deepseek-v4.1-flash", "choices": [{"finish_reason": "stop", "message": {"content": "{}"}}]},
     "did not confirm"),
    ({"model": OrcaRouter.model, "choices": [{"finish_reason": "stop", "message": {
        "content": '{"answer":"Answer","source_ids":["UNAVAILABLE"]}'}}]}, "unavailable government source"),
])
def test_orcarouter_rejects_incomplete_invalid_or_unexpected_replies(response, error):
    def reply(request):
        if request.method == "GET":
            return httpx.Response(200, json={"data": {"model": OrcaRouter.model, "total_cost": 0,
                                                        "cost_currency": "USD"}})
        return httpx.Response(200, headers={"X-Orca-Request-Id": "receipt-2"}, json=response)

    with httpx.Client(transport=httpx.MockTransport(reply)) as client:
        with pytest.raises(ProviderError, match=error):
            OrcaRouter("test-only-key", client).consult(empty_report(), [], "Synthetic question")


@pytest.mark.parametrize(("code", "expected", "source_ids"), [
    ("OBJ02", "white or light background", ["GOV-25", "GOV-02"]),
    ("OBJ05", "clarification for the name difference", ["GOV-25"]),
    ("OBJ08", "complete details in those form sections", ["GOV-25"]),
])
def test_known_objection_codes_get_only_the_limited_official_action(code, expected, source_ids):
    result = LocalChecklist().consult(objection_report(code), [], f"What does {code} mean?")

    assert expected in result["answer"]
    assert result["source_ids"] == source_ids


def test_obj05_does_not_invent_a_gazette_or_fixed_evidence_package():
    result = LocalChecklist().consult(objection_report("OBJ05"), [], "What should I do about this objection?")

    assert "clarification for the name difference" in result["answer"]
    assert "does not specify a universal Gazette" in result["answer"]
    assert "which document" in result["answer"]
    assert result["source_ids"] == ["GOV-25"]


def test_unknown_objection_code_is_referred_without_guessing():
    result = LocalChecklist().consult(objection_report("OBJ99"), [], "What should I do about this notice?")

    assert "can't safely map this code" in result["answer"]
    assert "does not prove the list is exhaustive" in result["answer"]
    assert result["source_ids"] == ["GOV-25"]


def test_unclear_objection_code_is_not_resolved_from_other_notice_text():
    result = LocalChecklist().consult(objection_report("OBJ05", ambiguous=True), [], "What should I do about this notice?")

    assert "I couldn't read one clear objection code" in result["answer"]
    assert result["source_ids"] == ["GOV-25"]


def test_manual_code_correction_maps_notice_without_persisting_notice_body():
    report = objection_report(correction="OBJ-05")

    assert report["case_objections"][0]["code"] == "OBJ05"
    assert "clarification for the name difference" in report["case_objections"][0]["text"]
    assert "documents" not in report["case_objections"][0]
    assert report["case_objections"][0]["sources"][0]["id"] == "GOV-25"


def test_objection_notice_does_not_change_the_passport_requirement_checklist():
    knowledge = Knowledge(Path(__file__).resolve().parents[2] / "knowledge")
    confirmed = {
        "applicant_name": "Fictional Applicant", "date_of_birth": "1998-01-01",
        "application_type": "fresh", "scheme": "normal", "present_address": "1 Sample Road, Pune",
        "employment_type": "other", "citizenship_basis": "birth", "non_ecr": "no",
    }
    baseline_case = {"confirmed": confirmed, "documents": [], "messages": []}
    notice_case = {"confirmed": confirmed, "documents": [{
        "id": "synthetic-notice-1", "type": "objection_notice",
        "fields": {"objection_code": {"value": "OBJ05", "ambiguous": False}}, "corrections": {},
    }], "messages": []}

    baseline = knowledge.report(baseline_case, date(2026, 12, 4))
    with_notice = knowledge.report(notice_case, date(2026, 12, 4))

    assert with_notice["scope"] == baseline["scope"]
    assert with_notice["requirements"] == baseline["requirements"]
    assert with_notice["eligibility"] == baseline["eligibility"]
    assert with_notice["findings"] == baseline["findings"]


def test_show_cause_appeal_and_grievance_routes_stay_distinct():
    report = objection_report("OBJ05")
    show_cause = LocalChecklist().consult(report, [], "How do I reply to a show-cause notice?")
    appeal = LocalChecklist().consult(report, [], "Can I appeal a pending objection?")
    grievance = LocalChecklist().consult(report, [], "Where do I raise a service grievance?")

    assert "written or typed reply" in show_cause["answer"]
    assert show_cause["source_ids"] == ["GOV-27"]
    assert "pending objection" in appeal["answer"] and "not, by itself" in appeal["answer"]
    assert appeal["source_ids"] == ["GOV-26"]
    assert "CPGRAMS" in grievance["answer"]
    assert grievance["source_ids"] == ["GOV-28"]


def test_objection_faq_citations_are_allowed_by_grounding_validator():
    from backend.app.consultation import Reply, validate_sources

    report = objection_report("OBJ05")
    answer = LocalChecklist().consult(report, [], "What does OBJ05 mean?")
    validate_sources(Reply(answer=answer["answer"], source_ids=answer["source_ids"]), report)


def test_orcarouter_answers_objection_code_without_provider_request():
    def unexpected_request(_request):
        pytest.fail("A direct official objection-code answer should not call a model provider.")

    with httpx.Client(transport=httpx.MockTransport(unexpected_request)) as client:
        result = OrcaRouter("test-only-key", client).consult(objection_report("OBJ05"), [], "What does OBJ05 mean?")

    assert "clarification for the name difference" in result["answer"]
    assert result["source_ids"] == ["GOV-25"]


def test_orcarouter_accepts_only_exact_economy_reply_with_zero_settled_cost():
    def reply(request):
        if request.method == "GET":
            return httpx.Response(200, json={"data": {"model": OrcaRouter.model, "total_cost": 0.0,
                                                        "cost_currency": "USD"}})
        return httpx.Response(200, headers={"X-Orca-Request-Id": "receipt-economy"}, json={
            "model": "deepseek-v4-1-flash-economy-261017",
            "choices": [{"finish_reason": "stop", "message": {
                "content": '{"answer":"Check the official checklist.","source_ids":[]}'}}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 8},
        })

    with httpx.Client(transport=httpx.MockTransport(reply)) as client:
        result = OrcaRouter("test-only-key", client).consult(empty_report(), [], "Synthetic question")

    assert result["model"] == "deepseek-v4-1-flash-economy-261017"
    assert result["usage"]["cost_usd"] == 0


@pytest.mark.parametrize(("receipt", "error"), [
    ({"model": OrcaRouter.model, "total_cost": 0.001, "cost_currency": "USD"}, "zero-cost"),
    ({"model": "deepseek/deepseek-v4.1-flash", "total_cost": 0, "cost_currency": "USD"}, "zero-cost"),
    ({"model": OrcaRouter.model, "total_cost": 0, "cost_currency": "EUR"}, "zero-cost"),
])
def test_orcarouter_rejects_paid_or_unpinned_cost_receipts(receipt, error):
    calls = []

    def reply(request):
        calls.append(request)
        if request.method == "GET":
            return httpx.Response(200, json={"data": receipt})
        return httpx.Response(200, headers={"X-Orca-Request-Id": "receipt-paid"}, json={
            "model": "deepseek-v4-1-flash-economy-261017",
            "choices": [{"finish_reason": "stop", "message": {
                "content": '{"answer":"Do this.","source_ids":[]}'}}],
        })

    with httpx.Client(transport=httpx.MockTransport(reply)) as client:
        with pytest.raises(ProviderError, match=error):
            OrcaRouter("test-only-key", client).consult(empty_report(), [], "Synthetic question")
    assert [request.method for request in calls] == ["POST", "GET"]


def test_orcarouter_discards_reply_if_settled_cost_is_unavailable_without_reposting(monkeypatch):
    calls = []
    monkeypatch.setattr("backend.app.consultation.time.sleep", lambda _seconds: None)

    def reply(request):
        calls.append(request.method)
        if request.method == "GET":
            return httpx.Response(404, json={"error": "not settled"})
        return httpx.Response(200, headers={"X-Orca-Request-Id": "receipt-pending"}, json={
            "model": "deepseek-v4-1-flash-economy-261017",
            "choices": [{"finish_reason": "stop", "message": {
                "content": '{"answer":"Do this.","source_ids":[]}'}}],
        })

    with httpx.Client(transport=httpx.MockTransport(reply)) as client:
        with pytest.raises(ProviderError, match="did not settle"):
            OrcaRouter("test-only-key", client).consult(empty_report(), [], "Synthetic question")

    assert calls == ["POST", "GET", "GET", "GET", "GET"]


def test_orcarouter_rejects_response_without_receipt_without_querying_or_reposting():
    calls = []

    def reply(request):
        calls.append(request.method)
        return httpx.Response(200, json={
            "model": "deepseek-v4-1-flash-economy-261017",
            "choices": [{"finish_reason": "stop", "message": {
                "content": '{"answer":"Do this.","source_ids":[]}'}}],
        })

    with httpx.Client(transport=httpx.MockTransport(reply)) as client:
        with pytest.raises(ProviderError, match="request receipt"):
            OrcaRouter("test-only-key", client).consult(empty_report(), [], "Synthetic question")

    assert calls == ["POST"]


def test_orcarouter_sanitizes_http_errors_and_does_not_fallback():
    requests = []

    def reply(request):
        requests.append(request)
        return httpx.Response(429, json={"error": {"message": "test-only upstream error"}})

    with httpx.Client(transport=httpx.MockTransport(reply)) as client:
        with pytest.raises(ProviderError, match="HTTP 429") as exc_info:
            OrcaRouter("test-only-key", client).consult(empty_report(), [], "Synthetic question")

    assert len(requests) == 1
    assert "test-only upstream error" not in str(exc_info.value)
    assert requests[0].url == "https://api.orcarouter.ai/v1/chat/completions"


def test_provider_configuration_reads_orcarouter_key_without_changing_model(monkeypatch):
    monkeypatch.setenv("PATRA_PROVIDER", "orcarouter")
    monkeypatch.setenv("ORCAROUTER_API_KEY", "test-only-key")

    provider = provider_from_env()

    assert isinstance(provider, OrcaRouter)
    assert provider.model == "deepseek/deepseek-v4.1-flash-free"
    assert provider.mode == "orcarouter"


def test_orcarouter_invalid_reply_returns_safe_api_error_without_saving_chat(tmp_path):
    def invalid_reply(request):
        if request.method == "GET":
            return httpx.Response(200, json={"data": {"model": OrcaRouter.model, "total_cost": 0,
                                                        "cost_currency": "USD"}})
        return httpx.Response(200, headers={"X-Orca-Request-Id": "receipt-invalid"}, json={
            "model": OrcaRouter.model, "choices": [{
                "finish_reason": "stop", "message": {"content": "not json"},
            }]})

    class RejectExposure:
        mode = "unconfigured"

        def assignment_for_case(self, _case_id):
            pytest.fail("An unenrolled synthetic demo must not emit an experiment exposure.")

    with httpx.Client(transport=httpx.MockTransport(invalid_reply)) as client:
        provider = OrcaRouter("test-only-key", client)
        with TestClient(create_app(tmp_path / "invalid.sqlite3", provider=provider, experiment=RejectExposure())) as api:
            demo = api.post("/api/demo").json()
            path = f"/api/cases/{demo['id']}"
            auth = {"Authorization": f"Bearer {demo['token']}"}
            response = api.post(path + "/chat", headers=auth, json={"message": "Synthetic question"})

            assert response.status_code == 503
            assert response.json() == {"detail": "OrcaRouter is unavailable or returned an invalid reply."}
            assert api.get(path, headers=auth).json()["messages"] == []
