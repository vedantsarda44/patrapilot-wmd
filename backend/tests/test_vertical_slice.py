from datetime import date
from types import SimpleNamespace

import httpx
import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend.app.consultation import Gemini, LocalChecklist, Ollama, OrcaRouter, ProviderError
from backend.app.experiments import ExperimentClient
from backend.app.knowledge import applies
from backend.app.main import UPLOAD_NOTICE_VERSION, create_app


def specimen(*rows):
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((50, 55), "FICTIONAL TRAINING SPECIMEN - NOT FOR OFFICIAL USE", fontsize=10)
        for i, row in enumerate(rows, start=1):
            page.insert_text((50, 76 + 18 * i), row, fontsize=11)
        return pdf.tobytes()


@pytest.fixture
def client(tmp_path, monkeypatch):
    # Upload tests use fictional fixtures and explicitly opt into the local
    # document pipeline so they exercise extraction behavior.
    monkeypatch.setenv("PATRA_ENV", "development")
    monkeypatch.setenv("PATRA_REAL_DOCUMENTS_ENABLED", "1")
    monkeypatch.setenv("PATRA_PRIVACY_REVIEWED", "1")
    with TestClient(create_app(tmp_path / "cases.sqlite3", today=lambda: date(2026, 11, 28),
                               experiment=SimpleNamespace(mode="unconfigured"))) as api:
        yield api


def create(client, fields=None):
    response = client.post("/api/cases", json={"fields": fields or {}})
    assert response.status_code == 201, response.text
    body = response.json()
    return f"/api/cases/{body['id']}", {"Authorization": f"Bearer {body['token']}"}


def test_case_token_cannot_read_or_mutate_another_case(client):
    first_path, first_auth = create(client, {"applicant_name": "Synthetic Birch"})
    second_path, second_auth = create(client, {"applicant_name": "Synthetic Cedar"})

    denied = client.get(first_path, headers=second_auth)
    assert denied.status_code == 404
    denied_update = client.patch(first_path + "/profile", headers=second_auth,
                                 json={"fields": {"applicant_name": "Synthetic Changed"}})
    assert denied_update.status_code == 404

    first = client.get(first_path, headers=first_auth)
    second = client.get(second_path, headers=second_auth)
    assert first.status_code == second.status_code == 200
    assert first.json()["profile"]["applicant_name"]["value"] == "Synthetic Birch"
    assert second.json()["profile"]["applicant_name"]["value"] == "Synthetic Cedar"


def tatkaal_clear_fields(dob, application_type="fresh", **overrides):
    born = date.fromisoformat(dob)
    today = date(2026, 11, 28)
    age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
    fields = {
        "date_of_birth": dob,
        "application_type": application_type,
        "scheme": "tatkaal",
        "applicant_name_change": "no",
        "rpo_address_jurisdiction": "inside",
        "tatkaal_background_screen": "no",
        "tatkaal_origin_screen": "no",
    }
    if application_type == "fresh":
        fields["tatkaal_fresh_category_screen"] = "no"
        if age >= 18:
            fields.update({"citizenship_basis": "birth", "non_ecr": "no"})
    else:
        fields.update({"relative_name_change": "no", "tatkaal_reissue_change_screen": "no"})
    if age < 18:
        fields["tatkaal_minor_annexure_c_screen"] = "no"
    fields.update(overrides)
    return fields


def upload(client, path, auth, payload, document_type=None):
    data = {"upload_notice_acknowledged": "true", "upload_notice_version": UPLOAD_NOTICE_VERSION}
    if document_type:
        data["document_type"] = document_type
    response = client.post(path + "/documents", headers=auth, data=data,
                           files={"file": ("opaque-name.pdf", payload, "application/pdf")})
    assert response.status_code == 201, response.text
    return response.json()


def test_objection_notice_upload_chat_and_manual_code_correction_are_source_grounded(client):
    path, auth = create(client)
    notice = specimen(
        "Passport Objection Notice", "Objection Code: OBJ-05",
        "Applicant Name: Fictitious Person", "File Number: EXAMPLE/123456",
    )

    document = upload(client, path, auth, notice)
    assert document["type"] == "objection_notice"
    assert set(document["fields"]) == {"objection_code"}
    assert "Fictitious Person" not in repr(document)
    assert "EXAMPLE/123456" not in repr(document)

    response = client.get(path + "/report", headers=auth)
    assert response.status_code == 200, response.text
    report = response.json()
    assert report["case_objections"][0]["code"] == "OBJ05"
    assert "clarification for the name difference" in report["case_objections"][0]["text"]

    answer = client.post(path + "/chat", headers=auth, json={"message": "What should I do about this notice?"})
    assert answer.status_code == 200, answer.text
    assert "does not specify a universal Gazette" in answer.json()["answer"]
    assert [source["id"] for source in answer.json()["sources"]] == ["GOV-25"]

    corrected = client.patch(path + f"/documents/{document['id']}", headers=auth,
                             json={"fields": {"objection_code": "OBJ08"}})
    assert corrected.status_code == 200, corrected.text
    updated = client.get(path + "/report", headers=auth).json()
    assert updated["case_objections"][0]["code"] == "OBJ08"
    assert "complete details in those form sections" in updated["case_objections"][0]["text"]
    assert client.patch(path + "/profile", headers=auth,
                        json={"fields": {"objection_code": "OBJ05"}}).status_code == 422

    removed = client.delete(path + f"/documents/{document['id']}", headers=auth)
    assert removed.status_code == 204
    current = client.get(path, headers=auth).json()
    assert current["documents"] == []
    assert current["messages"] == []
    assert client.get(path + "/report", headers=auth).json()["case_objections"] == []


def test_pdf_through_case_review_consultation_and_delete(client):
    path, auth = create(client)
    assert client.get(path).status_code == 404
    initial = upload(client, path, auth, specimen(
        "PASSPORT APPLICATION FORM", "Applicant Name: Devika Fictional",
        "Date of Birth: 2001-04-19", "Father Name: Prakash Fictional",
        "Application Type: Fresh", "Scheme: Normal", "Present Address: 10 Sample Lane, Example Nagar",
        "PIN: 411001", "Appointment Date: 2026-11-29", "Appointment Location: Sample PSK",
    ))
    assert initial["type"] == "application"
    assert initial["fields"]["date_of_birth"]["page"] == 1
    profile = client.get(path, headers=auth).json()["profile"]
    assert profile["date_of_birth"]["value"] == "2001-04-19"
    assert profile["date_of_birth"]["provenance"]["document_id"] == initial["id"]

    report = client.get(path + "/report", headers=auth).json()
    assert report["days_to_appointment"] == 1
    assert {item["field"] for item in report["questions"]} == {
        "employment_type", "non_ecr", "citizenship_basis", "applicant_name_change",
    }
    assert {r["purpose"] for r in report["requirements"]} == {"date_of_birth", "present_address", "non_ecr", "employee_evidence"}
    assert all(r["sources"] for r in report["requirements"])
    assert all(r["status"] == "no_matching_upload" for r in report["requirements"] if r["purpose"] in {"date_of_birth", "present_address"})
    assert all(r["status"] == "conditional" for r in report["requirements"] if r["purpose"] in {"non_ecr", "employee_evidence"})

    support = upload(client, path, auth, specimen("MATRICULATION CERTIFICATE",
                     "Applicant Name: Devika Fictional", "Date of Birth: 2001-04-20"))
    assert support["type"] == "matriculation_certificate"
    report = client.get(path + "/report", headers=auth).json()
    issue = next(i for i in report["findings"] if i["field"] == "date_of_birth")
    assert issue["severity"] == "material"
    assert issue["left"]["value"] == "2001-04-19"
    assert issue["right"]["value"] == "2001-04-20"
    dob_group = next(r for r in report["requirements"] if r["purpose"] == "date_of_birth")
    assert dob_group["status"] == "review_uploads"
    assert "aadhaar" not in {option["type"] for option in dob_group["options"]}

    first = client.post(path + "/chat", headers=auth, json={"message": "Help me check the birth date."})
    assert first.status_code == 200, first.text
    assert first.json()["mode"] == "deterministic" and first.json()["experiment"] is None
    assert "2001-04-20" in first.json()["answer"]
    assert "GOV-08" in first.json()["source_ids"]
    corrected = client.patch(path + f"/documents/{support['id']}", headers=auth,
                             json={"fields": {"date_of_birth": "2001-04-19"}})
    assert corrected.status_code == 200, corrected.text
    assert corrected.json()["fields"]["date_of_birth"]["value"] == "2001-04-20"
    update = client.patch(path + "/profile", headers=auth,
                              json={"fields": {"employment_type": "other", "non_ecr": "no",
                                               "citizenship_basis": "birth", "applicant_name_change": "no"}})
    assert update.status_code == 200, update.text
    report = client.get(path + "/report", headers=auth).json()
    assert not report["findings"]
    assert not report["questions"]
    assert next(r for r in report["requirements"] if r["purpose"] == "date_of_birth")["status"] == "candidate_documents_found"
    second = client.post(path + "/chat", headers=auth, json={"message": "Is the birth date still different?"})
    assert second.status_code == 200, second.text
    assert "2001-04-20" not in second.json()["answer"]
    assert len(client.get(path, headers=auth).json()["messages"]) == 4

    assert client.delete(path + f"/documents/{support['id']}", headers=auth).status_code == 204
    assert client.get(path, headers=auth).json()["messages"] == []
    assert client.delete(path, headers=auth).status_code == 204
    assert client.get(path, headers=auth).status_code == 404


@pytest.mark.parametrize(("dob", "expected"), [("2023-09-30", 7), ("2023-10-01", 1), ("2023-10-02", 1)])
def test_dob_cutoff_on_normal_fresh_minor_partial_path(client, dob, expected):
    path, auth = create(client, {"date_of_birth": dob, "application_type": "fresh", "scheme": "normal"})
    report = client.get(path + "/report", headers=auth).json()
    assert report["scope"] == "partial"
    assert len(report["requirements"]) == 1
    assert len(report["requirements"][0]["options"]) == expected
    assert report["requirements"][0]["options"][0]["type"] == "birth_certificate"


@pytest.mark.parametrize(("address_changed", "expected"), [("no", None), ("yes", "no_matching_upload"), (None, "conditional")])
def test_expiry_reissue_uses_address_condition_without_requiring_dob_proof(client, address_changed, expected):
    path, auth = create(client, {"date_of_birth": "1982-02-14", "application_type": "reissue", "scheme": "normal",
                                "reissue_reason": "expiry", "particulars_changed": "no", "address_changed": address_changed,
                                "expiry_over_three_years": "no"})
    report = client.get(path + "/report", headers=auth).json()
    statuses = {row["purpose"]: row["status"] for row in report["requirements"]}
    assert statuses["old_passport"] == "no_matching_upload"
    assert "date_of_birth" not in statuses
    assert statuses.get("present_address") == expected


def test_due_to_expire_unchanged_address_surfaces_live_advisor_conflict_without_changing_rule(client):
    path, auth = create(client, {
        "date_of_birth": "1982-02-14", "application_type": "reissue", "scheme": "normal",
        "employment_type": "other", "reissue_reason": "due to expire", "particulars_changed": "no",
        "address_changed": "no", "expiry_over_three_years": "no", "non_ecr": "yes",
    })
    report = client.get(path + "/report", headers=auth).json()
    statuses = {row["purpose"]: row["status"] for row in report["requirements"]}
    assert report["scope"] == "partial"
    assert statuses["old_passport"] == "no_matching_upload"
    assert "present_address" not in statuses
    assert any("Source conflict for this tested profile" in gap for gap in report["coverage_gaps"])
    assert any("Optional precaution" in gap and "not marking it mandatory" in gap
               for gap in report["coverage_gaps"])
    assert {"GOV-02", "GOV-24"} <= {source["id"] for source in report["official_help"]}
    assert set(report["coverage_gap_source_ids"]) == {"GOV-02", "GOV-24"}
    chat = client.post(path + "/chat", headers=auth,
                       json={"message": "Do I need present address proof for this reissue?"})
    assert chat.status_code == 200
    assert "cannot resolve this discrepancy" in chat.json()["answer"]
    assert {"GOV-02", "GOV-24"} <= set(chat.json()["source_ids"])


def test_lost_reissue_uses_partial_row_d_without_universal_checklist(client):
    path, auth = create(client, {"date_of_birth": "1982-02-14", "application_type": "reissue",
                                "scheme": "normal", "reissue_reason": "lost"})
    report = client.get(path + "/report", headers=auth).json()
    assert report["scope"] == "partial"
    purposes = {item["purpose"] for item in report["requirements"]}
    assert purposes == {"present_address", "date_of_birth", "lost_stolen_police_report", "lost_damaged_affidavit"}
    assert not any(item["purpose"] == "old_passport" for item in report["requirements"])
    assert report["official_help"]


def test_older_expiry_surfaces_conditional_verification_documents(client):
    path, auth = create(client, {"date_of_birth": "1982-02-14", "application_type": "reissue", "scheme": "normal",
                                "reissue_reason": "validity expired more than 3 years ago", "particulars_changed": "no"})
    report = client.get(path + "/report", headers=auth).json()
    assert report["scope"] == "partial"
    assert {item["purpose"] for item in report["requirements"]} == {"old_passport", "present_address", "retired_employee_evidence"}
    assert any("more than three years" in text for text in report["coverage_gaps"])


@pytest.mark.parametrize(("reason", "purposes"), [
    ("exhaustion of visa pages", {"old_passport"}),
    ("reissue of short validity passport", {"old_passport", "short_validity_evidence"}),
])
def test_verified_normal_reissue_branches(client, reason, purposes):
    path, auth = create(client, {"date_of_birth": "1982-02-14", "application_type": "reissue", "scheme": "normal",
                                "reissue_reason": reason, "particulars_changed": "no", "address_changed": "no",
                                "employment_type": "other"})
    report = client.get(path + "/report", headers=auth).json()
    assert report["scope"] == "baseline"
    assert {item["purpose"] for item in report["requirements"]} == purposes


@pytest.mark.parametrize("extra", [{"application_type": "reissue", "reissue_reason": "lost passport"},
                                   {"application_type": "fresh", "citizenship_basis": "naturalization"}])
def test_tatkaal_covers_explicit_ineligibility_aliases(client, extra):
    path, auth = create(client, {"date_of_birth": "1982-02-14", "scheme": "tatkaal", **extra})
    report = client.get(path + "/report", headers=auth).json()
    assert report["eligibility"]
    assert not report["requirements"]


def test_demo_creates_actual_intake_and_support_fields(client):
    response = client.post("/api/demo")
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["is_demo"]
    assert [doc["type"] for doc in data["documents"]] == ["application", "matriculation_certificate"]
    auth = {"Authorization": f"Bearer {data['token']}"}
    report = client.get(f"/api/cases/{data['id']}/report", headers=auth).json()
    assert {issue["field"] for issue in report["findings"]} == {"date_of_birth"}


@pytest.mark.parametrize(("dob", "count", "length"), [("1982-02-14", 3, 12), ("2008-11-28", 3, 12), ("2012-02-14", 2, 5)])
def test_tatkaal_document_count_excludes_last_passport_on_fresh(client, dob, count, length):
    path, auth = create(client, tatkaal_clear_fields(dob))
    report = client.get(path + "/report", headers=auth).json()
    assert report["scope"] == "partial"
    group = next(item for item in report["requirements"] if item["purpose"] == "tatkaal_additional_documents")
    assert group["minimum"] == count and len(group["options"]) == length
    assert any(item["purpose"] == "date_of_birth" for item in report["requirements"])
    assert not report["eligibility"]
    assert {source["id"] for source in group["sources"]} == {"GOV-05", "GOV-18", "GOV-19"}


def test_tatkaal_minor_reissue_options_include_last_passport_only_from_minor_list(client):
    path, auth = create(client, tatkaal_clear_fields(
        "2012-02-14", "reissue", reissue_reason="expiry"
    ))
    report = client.get(path + "/report", headers=auth).json()

    group = next(item for item in report["requirements"]
                 if item["purpose"] == "tatkaal_additional_documents")
    option_numbers = {option["number"] for option in group["options"]}
    assert group["minimum"] == 2
    assert option_numbers == {1, 2, 3, 4, 5, 6}
    assert next(option for option in group["options"] if option["number"] == 6)["type"] == "old_passport"


def test_tatkaal_explicit_relative_change_is_reissue_exclusion(client):
    path, auth = create(client, {"date_of_birth": "1982-02-14", "application_type": "reissue",
                                "scheme": "tatkaal", "relative_name_change": "yes"})
    report = client.get(path + "/report", headers=auth).json()
    assert len(report["eligibility"]) == 1
    assert "father, mother or spouse" in report["eligibility"][0]["text"]
    assert report["requirements"] == []


def test_tatkaal_name_change_warning_preserves_portal_and_booklet_conflict(client):
    path, auth = create(client, tatkaal_clear_fields("1982-02-14", applicant_name_change="yes"))
    report = client.get(path + "/report", headers=auth).json()

    assert report["requirements"] == []
    assert len(report["eligibility"]) == 1
    finding = report["eligibility"][0]
    assert finding["status"] == "source_conflict_requires_confirmation"
    assert "current Passport Seva Tatkaal page" in finding["text"]
    assert "official booklet" in finding["text"]
    assert finding["source_ids"] == ["GOV-02", "GOV-05", "GOV-20"]
    assert {source["id"] for source in finding["sources"]} == {"GOV-02", "GOV-05", "GOV-20"}


@pytest.mark.parametrize(("dob", "expected_count", "warn_exact_age"), [
    ("2008-11-29", 2, False),  # 17, one day before the 18th birthday
    ("2008-11-28", 3, True),   # exactly 18 on the test date
    ("2007-11-28", 3, False),  # 19 on the test date
])
def test_tatkaal_age_boundary_keeps_statutory_count_and_flags_exact_18(client, dob, expected_count, warn_exact_age):
    path, auth = create(client, tatkaal_clear_fields(dob))
    report = client.get(path + "/report", headers=auth).json()

    groups = [item for item in report["requirements"] if item["purpose"] == "tatkaal_additional_documents"]
    assert groups, {"scope": report["scope"], "eligibility": report["eligibility"], "questions": report["questions"]}
    group = groups[0]
    assert group["minimum"] == expected_count
    age_notices = [text for text in report["coverage_gaps"] if "exactly 18" in text]
    assert bool(age_notices) is warn_exact_age
    if warn_exact_age:
        assert "three additional documents" in age_notices[0]
        assert report["eligibility"] == []
        assert set(report["coverage_gap_source_ids"]) >= {"GOV-05", "GOV-18", "GOV-19", "GOV-20"}
        assert {source["id"] for source in report["official_help"]} >= {"GOV-05", "GOV-18", "GOV-19", "GOV-20"}


def test_tatkaal_hides_additional_document_count_until_screening_is_complete(client):
    fields = {"date_of_birth": "1982-02-14", "application_type": "fresh", "scheme": "tatkaal",
              "applicant_name_change": "no", "rpo_address_jurisdiction": "inside",
              "citizenship_basis": "birth", "non_ecr": "no"}
    path, auth = create(client, fields)
    report = client.get(path + "/report", headers=auth).json()
    assert not any(item["purpose"] == "tatkaal_additional_documents" for item in report["requirements"])
    assert {item["field"] for item in report["questions"]} >= {
        "tatkaal_background_screen", "tatkaal_origin_screen", "tatkaal_fresh_category_screen",
    }


@pytest.mark.parametrize(("field", "dob", "application_type", "overrides"), [
    ("tatkaal_background_screen", "1982-02-14", "fresh", {}),
    ("tatkaal_origin_screen", "1982-02-14", "fresh", {}),
    ("tatkaal_fresh_category_screen", "1982-02-14", "fresh", {}),
    ("tatkaal_reissue_change_screen", "1982-02-14", "reissue", {"reissue_reason": "expiry"}),
    ("tatkaal_minor_annexure_c_screen", "2012-02-14", "fresh", {}),
])
def test_each_confirmed_tatkaal_exclusion_screen_blocks_document_count(client, field, dob, application_type, overrides):
    fields = tatkaal_clear_fields(dob, application_type, **overrides)
    fields[field] = "yes"
    path, auth = create(client, fields)
    report = client.get(path + "/report", headers=auth).json()
    assert report["eligibility"]
    assert report["eligibility"][0]["status"] == "published_exclusion_matches_confirmed_fact"
    assert not report["requirements"]
    assert report["eligibility"][0]["source_ids"] in (["GOV-05"], ["GOV-02", "GOV-05"])


def test_unsure_tatkaal_screen_routes_to_official_confirmation_and_hides_count(client):
    path, auth = create(client, tatkaal_clear_fields("1982-02-14", tatkaal_background_screen="unsure"))
    report = client.get(path + "/report", headers=auth).json()
    assert report["eligibility"][0]["status"] == "official_confirmation_required"
    assert not report["requirements"]
    assert {source["id"] for source in report["eligibility"][0]["sources"]} == {"GOV-05"}


def test_tatkaal_unsure_jurisdiction_does_not_clear_eligibility_screen(client):
    path, auth = create(client, tatkaal_clear_fields("1982-02-14", rpo_address_jurisdiction="unsure"))
    report = client.get(path + "/report", headers=auth).json()
    assert report["eligibility"][0]["status"] == "official_confirmation_required"
    assert not report["requirements"]


@pytest.mark.parametrize(("field", "application_type", "overrides"), [
    ("applicant_name_change", "fresh", {}),
    ("rpo_address_jurisdiction", "fresh", {}),
    ("relative_name_change", "reissue", {"reissue_reason": "expiry"}),
])
def test_missing_direct_tatkaal_route_fact_keeps_count_hidden_and_asks(client, field, application_type, overrides):
    fields = tatkaal_clear_fields("1982-02-14", application_type, **overrides)
    fields.pop(field)
    path, auth = create(client, fields)
    report = client.get(path + "/report", headers=auth).json()
    assert not any(item["purpose"] == "tatkaal_additional_documents" for item in report["requirements"])
    assert field in {item["field"] for item in report["questions"]}


@pytest.mark.parametrize(("field", "application_type", "overrides"), [
    ("applicant_name_change", "fresh", {}),
    ("relative_name_change", "reissue", {"reissue_reason": "expiry"}),
])
def test_unsure_direct_tatkaal_name_fact_routes_to_official_confirmation(client, field, application_type, overrides):
    fields = tatkaal_clear_fields("1982-02-14", application_type, **overrides)
    fields[field] = "unsure"
    path, auth = create(client, fields)
    report = client.get(path + "/report", headers=auth).json()
    assert report["eligibility"][0]["status"] == "official_confirmation_required"
    assert not report["requirements"]


def fresh_name_change_fields(**overrides):
    return {
        "applicant_name": "Asha Example",
        "date_of_birth": "1990-02-14",
        "application_type": "fresh",
        "scheme": "normal",
        "present_address": "12 Example Road, Pune",
        "employment_type": "other",
        "citizenship_basis": "birth",
        "non_ecr": "no",
        "applicant_name_change": "yes",
        **overrides,
    }


def test_fresh_general_name_change_shows_exact_rows_without_false_ready_status(client):
    path, auth = create(client, fresh_name_change_fields(fresh_name_change_type="other_change"))
    report = client.get(path + "/report", headers=auth).json()

    assert report["scope"] == "partial"
    assert [item["id"] for item in report["name_change_guidance"]] == ["fresh_general"]
    guidance = report["name_change_guidance"][0]
    assert "document 1 showing the new name" in guidance["text"]
    assert "document 2 showing the old name" in guidance["text"]
    assert "documents in the old name are allowed" in guidance["text"]
    assert "two local newspaper clippings" in guidance["text"]
    assert "at least two public/school documents" in guidance["text"]
    assert "cannot apply under Tatkaal" in guidance["text"]
    assert {source["id"] for source in guidance["sources"]} == {"GOV-02", "GOV-03"}
    assert any("not automatically validated" in gap for gap in report["coverage_gaps"])
    assert not any(group["purpose"] == "name_change" for group in report["requirements"])

    answer = client.post(path + "/chat", headers=auth, json={"message": "What documents for my name change?"}).json()
    assert "A.12 Change in name" in answer["answer"] or "A.12" in answer["answer"]
    assert "document 55" in answer["answer"]
    assert {source["id"] for source in answer["sources"]} == {"GOV-02", "GOV-03"}


def test_fresh_marriage_surname_change_uses_distinct_a13_row(client):
    path, auth = create(client, fresh_name_change_fields(fresh_name_change_type="marriage_surname"))
    report = client.get(path + "/report", headers=auth).json()
    guidance = report["name_change_guidance"][0]

    assert guidance["id"] == "fresh_marriage_surname"
    assert "document 41 if post-police verification applies" in guidance["text"]
    assert "document 14 or 56" in guidance["text"]
    assert "Registrar of Marriage" in guidance["text"]
    assert "joint photo declaration" in guidance["text"]
    assert "cannot confirm Tatkaal eligibility" in guidance["text"]


def test_fresh_name_change_asks_for_row_and_shows_both_without_selecting_one(client):
    fields = fresh_name_change_fields()
    fields.pop("fresh_name_change_type", None)
    path, auth = create(client, fields)
    report = client.get(path + "/report", headers=auth).json()

    assert "fresh_name_change_type" in {item["field"] for item in report["questions"]}
    assert report["name_change_guidance"][0]["id"] == "fresh_unclassified"
    assert "A.12" in report["name_change_guidance"][0]["text"]
    assert "A.13" in report["name_change_guidance"][0]["text"]


def test_fresh_name_change_no_answer_is_an_explicit_intake_question(client):
    fields = fresh_name_change_fields()
    fields.pop("applicant_name_change")
    path, auth = create(client, fields)
    report = client.get(path + "/report", headers=auth).json()

    assert report["scope"] == "partial"
    assert "applicant_name_change" in {item["field"] for item in report["questions"]}
    assert not report["name_change_guidance"]
    assert any("Confirm whether the name requested" in gap for gap in report["coverage_gaps"])


def test_fresh_minor_name_change_does_not_inherit_adult_a12_documents(client):
    fields = {
        "applicant_name": "Asha Example", "date_of_birth": "2014-02-14",
        "application_type": "fresh", "scheme": "normal", "present_address": "12 Example Road",
        "applicant_name_change": "yes",
    }
    path, auth = create(client, fields)
    report = client.get(path + "/report", headers=auth).json()

    assert report["scope"] == "partial"
    assert report["name_change_guidance"][0]["id"] == "fresh_minor"
    assert "does not resolve the separate name-change evidence" in report["name_change_guidance"][0]["text"]
    assert "document 55" not in report["name_change_guidance"][0]["text"]


@pytest.mark.parametrize(("change_type", "expected"), [
    ("other_change", "tatkaal_route_excluded"),
    ("marriage_surname", "tatkaal_route_conflict"),
])
def test_fresh_tatkaal_name_change_does_not_overgeneralize_the_conflict(client, change_type, expected):
    fields = tatkaal_clear_fields("1990-02-14", applicant_name_change="yes",
                                  fresh_name_change_type=change_type)
    path, auth = create(client, fields)
    report = client.get(path + "/report", headers=auth).json()

    assert report["name_change_guidance"][0]["id"] == expected
    assert not report["requirements"]
    assert {source["id"] for source in report["name_change_guidance"][0]["sources"]} == {
        "GOV-02", "GOV-05", "GOV-20",
    }


def test_chat_uses_the_case_specific_tatkaal_name_change_row(client):
    fields = tatkaal_clear_fields("1990-02-14", applicant_name_change="yes",
                                  fresh_name_change_type="other_change")
    path, auth = create(client, fields)
    answer = client.post(path + "/chat", headers=auth,
                         json={"message": "Can I apply under Tatkaal with this name change?"}).json()

    assert "A.12" in answer["answer"]
    assert "explicitly says it cannot use Tatkaal" in answer["answer"]
    assert "sources align on excluding this row" in answer["answer"]
    assert "These sources do not resolve every case consistently" not in answer["answer"]
    assert {source["id"] for source in answer["sources"]} == {"GOV-02", "GOV-05", "GOV-20"}


@pytest.mark.parametrize(("route", "phrase"), [
    ("marriage", "E.1"),
    ("divorce_or_separation", "E.2"),
    ("remarriage", "E.3"),
    ("phonetic_discrepancy", "E.4"),
    ("government_employee", "E.6"),
    ("spouse_name_addition", "E.13"),
])
def test_reissue_name_change_descriptions_map_to_distinct_rows(client, route, phrase):
    fields = {
        "applicant_name": "Asha Example", "date_of_birth": "1990-02-14",
        "application_type": "reissue", "scheme": "normal", "present_address": "12 Example Road",
        "employment_type": "other", "reissue_reason": "other", "particulars_changed": "yes",
        "applicant_name_change": "yes", "reissue_name_change_type": route,
    }
    path, auth = create(client, fields)
    report = client.get(path + "/report", headers=auth).json()

    assert phrase in report["name_change_guidance"][0]["title"]
    assert report["scope"] == "out_of_scope"
    assert any("not automatically validated" in gap for gap in report["coverage_gaps"])


@pytest.mark.parametrize(("name_type", "relative_type", "expected"), [
    ("major_change", None, "tatkaal_route_excluded"),
    (None, "father_or_mother", "tatkaal_route_excluded"),
    ("phonetic_discrepancy", None, "tatkaal_route_conflict"),
])
def test_reissue_tatkaal_name_guidance_distinguishes_exclusion_from_conflict(
        client, name_type, relative_type, expected):
    fields = tatkaal_clear_fields("1990-02-14", "reissue", reissue_reason="expiry",
                                  relative_name_change="no" if relative_type is None else "yes",
                                  applicant_name_change="yes" if relative_type is None else "no")
    if name_type:
        fields["reissue_name_change_type"] = name_type
    if relative_type:
        fields["relative_name_change_type"] = relative_type
    path, auth = create(client, fields)
    report = client.get(path + "/report", headers=auth).json()

    assert report["name_change_guidance"][0]["id"] == expected
    assert not report["requirements"]


def test_reissue_tatkaal_applicant_and_parent_name_changes_remain_unresolved(client):
    fields = tatkaal_clear_fields("1990-02-14", "reissue", reissue_reason="expiry",
                                  relative_name_change="yes", applicant_name_change="yes",
                                  reissue_name_change_type="unsure",
                                  relative_name_change_type="father_or_mother")
    path, auth = create(client, fields)
    report = client.get(path + "/report", headers=auth).json()

    assert report["name_change_guidance"][0]["id"] == "tatkaal_route_conflict"
    assert "cannot confirm Tatkaal eligibility" in report["name_change_guidance"][0]["text"]
    assert not report["requirements"]


def test_reissue_major_name_and_parent_name_routes_are_kept_separate(client):
    major_fields = {
        "applicant_name": "Asha Example", "date_of_birth": "1990-02-14",
        "application_type": "reissue", "scheme": "normal", "present_address": "12 Example Road",
        "employment_type": "other", "reissue_reason": "other", "particulars_changed": "yes",
        "applicant_name_change": "yes", "reissue_name_change_type": "major_change",
        "relative_name_change": "no",
    }
    path, auth = create(client, major_fields)
    major = client.get(path + "/report", headers=auth).json()
    assert major["name_change_guidance"][0]["id"] == "reissue_major"
    assert "document 5, document 13, and document 55" in major["name_change_guidance"][0]["text"]
    assert "cannot apply under Tatkaal" in major["name_change_guidance"][0]["text"]

    parent_fields = {**major_fields, "applicant_name_change": "no", "relative_name_change": "yes",
                     "relative_name_change_type": "father_or_mother"}
    parent_path, parent_auth = create(client, parent_fields)
    parent = client.get(parent_path + "/report", headers=parent_auth).json()
    assert parent["name_change_guidance"][0]["id"] == "reissue_parent_name"
    assert "document 6" in parent["name_change_guidance"][0]["text"]
    assert "document 39" in parent["name_change_guidance"][0]["text"]
    assert "document 40" in parent["name_change_guidance"][0]["text"]
    assert "separate from changing the applicant's own name" in parent["name_change_guidance"][0]["text"]


def test_tatkaal_reissue_damaged_category_requires_classification(client):
    fields = tatkaal_clear_fields("1982-02-14", "reissue", reissue_reason="damaged")
    path, auth = create(client, fields)
    report = client.get(path + "/report", headers=auth).json()
    assert not any(item["purpose"] == "tatkaal_additional_documents" for item in report["requirements"])
    assert "passport_damaged_beyond_recognition" in {item["field"] for item in report["questions"]}

    unsure_path, unsure_auth = create(client, {
        **fields, "passport_damaged_beyond_recognition": "unsure",
    })
    unsure = client.get(unsure_path + "/report", headers=unsure_auth).json()
    assert unsure["eligibility"][0]["status"] == "official_confirmation_required"
    assert not unsure["requirements"]


def test_over_limit_and_invalid_uploads_do_not_mutate_case(client):
    path, auth = create(client)
    for content, expected in ((b"text file", 422), (b"x" * (8 * 1024 * 1024 + 1), 413)):
        response = client.post(path + "/documents", headers=auth,
                               data={"upload_notice_acknowledged": "true", "upload_notice_version": UPLOAD_NOTICE_VERSION},
                               files={"file": ("x.pdf", content, "application/pdf")})
        assert response.status_code == expected, response.text
    assert not client.get(path, headers=auth).json()["documents"]


def test_unsupported_document_type_does_not_mutate_case(client):
    path, auth = create(client)
    response = client.post(path + "/documents", headers=auth,
                           data={"upload_notice_acknowledged": "true",
                                 "upload_notice_version": UPLOAD_NOTICE_VERSION,
                                 "document_type": "synthetic_unknown_type"},
                           files={"file": ("specimen.pdf", specimen("Applicant Name: Fictional Person"),
                                           "application/pdf")})

    assert response.status_code == 422
    assert "unsupported document_type" in response.json()["detail"].casefold()
    assert client.get(path, headers=auth).json()["documents"] == []


def test_upload_requires_current_notice_acknowledgement(client):
    path, auth = create(client)
    files = {"file": ("fictional.pdf", specimen("Applicant Name: Fictional Person"), "application/pdf")}
    missing = client.post(path + "/documents", headers=auth, files=files)
    assert missing.status_code == 422
    outdated = client.post(path + "/documents", headers=auth,
                           data={"upload_notice_acknowledged": "true", "upload_notice_version": "old-notice"},
                           files=files)
    assert outdated.status_code == 422
    declined = client.post(path + "/documents", headers=auth,
                           data={"upload_notice_acknowledged": "false", "upload_notice_version": UPLOAD_NOTICE_VERSION},
                           files=files)
    assert declined.status_code == 422
    assert not client.get(path, headers=auth).json()["documents"]
    accepted = upload(client, path, auth, specimen("Applicant Name: Fictional Person"))
    assert accepted["upload_notice_acknowledgement"]["version"] == UPLOAD_NOTICE_VERSION
    assert accepted["upload_notice_acknowledgement"]["recorded_at"]


def test_unknown_conditions_do_not_turn_into_false():
    conditions = {"application_type": "reissue", "address_changed": "yes"}
    assert applies({"application_type": "reissue"}, conditions) is None
    assert applies({"application_type": "fresh"}, conditions) is False


def test_provider_rejects_unavailable_source_in_a_structured_reply():
    def invalid_reply(_request):
        return httpx.Response(200, json={"done": True, "message": {"content": '{"answer":"Fake", "source_ids":["FAKE-1"]}'}})

    with httpx.Client(transport=httpx.MockTransport(invalid_reply), base_url="http://local.test") as transport:
        provider = Ollama("local-test", transport)
        report = {"requirements": [], "findings": [], "profile": {}, "questions": [], "coverage_gaps": [],
                  "days_to_appointment": None, "appointment": [], "recommendations": []}
        with pytest.raises(ProviderError, match="unavailable government source"):
            provider.consult(report, [], "What should I bring?")


@pytest.mark.parametrize("provider_mode", ["gemini", "orcarouter"])
def test_hosted_provider_synthetic_only_and_local_demo_does_not_expose(tmp_path, provider_mode):
    calls = []

    def reply(request):
        calls.append(request)
        if provider_mode == "gemini":
            return httpx.Response(200, json={"modelVersion": "gemini-test", "candidates": [{
                "finishReason": "STOP", "content": {"parts": [{"text": '{"answer":"Check the originals.","source_ids":["GOV-08"]}'}]},
            }]})
        if request.method == "GET":
            assert request.url.params["id"] == "receipt-synthetic-demo"
            return httpx.Response(200, json={"data": {"model": OrcaRouter.model, "total_cost": 0,
                                                        "cost_currency": "USD"}})
        return httpx.Response(200, headers={"X-Orca-Request-Id": "receipt-synthetic-demo"}, json={
            "model": "deepseek-v4-1-flash-economy-261017", "choices": [{"finish_reason": "stop",
            "message": {"content": '{"answer":"Check the originals.","source_ids":["GOV-08"]}'}}]})

    class RejectExposure:
        mode = "flagsmith"

        def assignment_for_case(self, _case_id):
            pytest.fail("An ordinary or demo case must not emit experiment exposure.")

    with httpx.Client(transport=httpx.MockTransport(reply)) as transport:
        provider = (Gemini("gemini-test", "fixture-secret", transport) if provider_mode == "gemini"
                    else OrcaRouter("fixture-secret", transport))
        app = create_app(tmp_path / f"{provider_mode}.sqlite3", provider=provider, experiment=RejectExposure())
        with TestClient(app) as api:
            path, auth = create(api)
            refused = api.post(path + "/chat", headers=auth, json={"message": "Synthetic test text only."})
            assert refused.status_code == 422 and not calls
            assert api.get(path, headers=auth).json()["messages"] == []
            assert api.post("/api/cases", json={"enroll_experiment": True}).status_code == 422
            demo = api.post("/api/demo").json()
            demo_auth = {"Authorization": f"Bearer {demo['token']}"}
            result = api.post(f"/api/cases/{demo['id']}/chat", headers=demo_auth, json={"message": "What should I check?"})
            assert result.status_code == 200, result.text
            expected_model = "gemini-test" if provider_mode == "gemini" else "deepseek-v4-1-flash-economy-261017"
            expected_host = "generativelanguage.googleapis.com" if provider_mode == "gemini" else "api.orcarouter.ai"
            assert result.json()["model"] == expected_model and result.json()["experiment"] is None
            assert calls[0].method == "POST" and calls[0].url.host == expected_host
            if provider_mode == "gemini":
                assert len(calls) == 1
                assert calls[0].headers["x-goog-api-key"] == "fixture-secret"
            else:
                assert len(calls) == 2 and calls[1].method == "GET"
                assert calls[0].headers["authorization"] == "Bearer fixture-secret"
                assert calls[0].headers["x-orcarouter-include-cost"] == "true"
            assert not calls[0].url.query


def test_production_blocks_upload_before_body_parsing_and_rejects_client_marked_synthetic(tmp_path, monkeypatch):
    import base64
    import json

    monkeypatch.setenv("PATRA_ENV", "production")
    monkeypatch.setenv("PATRA_CASE_ENCRYPTION_KEYS", json.dumps({
        "test-v1": base64.b64encode(b"P" * 32).decode("ascii")
    }))
    monkeypatch.setenv("PATRA_CASE_ENCRYPTION_ACTIVE_KEY_ID", "test-v1")
    monkeypatch.delenv("PATRA_REAL_DOCUMENTS_ENABLED", raising=False)
    monkeypatch.delenv("PATRA_PRIVACY_REVIEWED", raising=False)

    with TestClient(create_app(tmp_path / "production-preview.sqlite3")) as api:
        assert api.post("/api/cases", json={"synthetic": True}).status_code == 403
        demo = api.post("/api/demo").json()
        auth = {"Authorization": f"Bearer {demo['token']}", "Content-Type": "multipart/form-data"}
        response = api.post(f"/api/cases/{demo['id']}/documents", headers=auth,
                            content=b"not a parseable multipart body")
        assert response.status_code == 403, response.text
        assert "uploads are disabled" in response.json()["detail"].casefold()

    monkeypatch.setenv("PATRA_REAL_DOCUMENTS_ENABLED", "1")
    monkeypatch.setenv("PATRA_PRIVACY_REVIEWED", "1")
    with TestClient(create_app(tmp_path / "reviewed-preview.sqlite3")) as api:
        demo = api.post("/api/demo").json()
        demo_auth = {"Authorization": f"Bearer {demo['token']}"}
        synthetic_upload = api.post(f"/api/cases/{demo['id']}/documents", headers=demo_auth,
                                    data={"upload_notice_acknowledged": "true", "upload_notice_version": UPLOAD_NOTICE_VERSION},
                                    files={"file": ("fictional.pdf", specimen("Applicant Name: Synthetic Example"), "application/pdf")})
        assert synthetic_upload.status_code == 403
        assert "read-only" in synthetic_upload.json()["detail"].casefold()

        real_case = api.post("/api/cases", json={}).json()
        real_auth = {"Authorization": f"Bearer {real_case['token']}"}
        accepted = api.post(f"/api/cases/{real_case['id']}/documents", headers=real_auth,
                            data={"upload_notice_acknowledged": "true", "upload_notice_version": UPLOAD_NOTICE_VERSION},
                            files={"file": ("fictional.pdf", specimen("Applicant Name: Synthetic Example"), "application/pdf")})
        assert accepted.status_code == 201, accepted.text


def test_public_preview_is_read_only_and_general_chat_is_stateless(tmp_path, monkeypatch):
    import base64
    import json
    import sqlite3

    monkeypatch.setenv("PATRA_ENV", "production")
    monkeypatch.setenv("PATRA_CASE_ENCRYPTION_KEYS", json.dumps({
        "test-v1": base64.b64encode(b"R" * 32).decode("ascii")
    }))
    monkeypatch.setenv("PATRA_CASE_ENCRYPTION_ACTIVE_KEY_ID", "test-v1")
    monkeypatch.delenv("PATRA_REAL_DOCUMENTS_ENABLED", raising=False)
    monkeypatch.delenv("PATRA_PRIVACY_REVIEWED", raising=False)

    provider_calls = []

    class HostedProvider:
        mode = "gemini"
        hosted = True

        def consult(self, *_args):
            provider_calls.append(True)
            return {"answer": "Should never be returned.", "source_ids": []}

    database = tmp_path / "readonly-preview.sqlite3"
    with TestClient(create_app(database, today=lambda: date(2026, 12, 5), provider=HostedProvider(),
                               experiment=SimpleNamespace(mode="unconfigured"))) as api:
        health = api.get("/api/health").json()
        assert health["public_preview_read_only"] is True
        assert api.post("/api/cases", json={}).status_code == 403

        question = "My Aadhaar is 123456789012. What does Non-ECR status mean?"
        reply = api.post("/api/general-chat", json={"message": question})
        assert reply.status_code == 200, reply.text
        assert "Non-ECR" in reply.json()["answer"]
        assert "123456789012" not in reply.json()["answer"]
        assert reply.json()["sources"]
        assert provider_calls == []
        with sqlite3.connect(database) as connection:
            assert connection.execute("SELECT COUNT(*) FROM cases").fetchone()[0] == 0

        demo = api.post("/api/demo").json()
        second_demo = api.post("/api/demo").json()
        assert second_demo["id"] == demo["id"]
        assert second_demo["token"] == demo["token"]
        path = f"/api/cases/{demo['id']}"
        auth = {"Authorization": f"Bearer {demo['token']}"}
        document_id = demo["documents"][0]["id"]
        assert api.patch(path + "/profile", headers=auth,
                         json={"fields": {"applicant_name": "Should Not Persist"}}).status_code == 403
        assert api.put(path + "/experience-rating", headers=auth, json={"rating": 5}).status_code == 403
        demo_chat = api.post(path + "/chat", headers=auth,
                             json={"message": "What should I do about the date of birth difference?"})
        assert demo_chat.status_code == 200, demo_chat.text
        assert "2001-04-19" in demo_chat.json()["answer"]
        assert "2001-04-20" in demo_chat.json()["answer"]
        assert demo_chat.json()["sources"]
        assert api.patch(path + f"/documents/{document_id}", headers=auth,
                         json={"fields": {"applicant_name": "Edited"}}).status_code == 403
        assert api.delete(path + f"/documents/{document_id}", headers=auth).status_code == 403
        assert api.delete(path, headers=auth).status_code == 403
        readback = api.get(path, headers=auth)
        assert readback.status_code == 200
        assert readback.json()["messages"] == []
        with sqlite3.connect(database) as connection:
            assert connection.execute("SELECT COUNT(*) FROM cases").fetchone()[0] == 1
        assert provider_calls == []


def test_invalid_live_reply_retains_the_exposed_arm(tmp_path):
    class TimedOut:
        mode = "gemini"

        def consult(self, *_args):
            raise ProviderError("Provider timed out.")

    class Experiment:
        mode = "flagsmith"

        def assignment_for_case(self, _case_id):
            return {"variant": "expert", "mode": "flagsmith", "exposed": True, "identity": "private-fixture"}

    with TestClient(create_app(tmp_path / "exposure.sqlite3", provider=TimedOut(), experiment=Experiment())) as api:
        session = api.post("/api/cases", json={"synthetic": True, "enroll_experiment": True}).json()
        path = f"/api/cases/{session['id']}"
        auth = {"Authorization": f"Bearer {session['token']}"}
        assert api.get(path, headers=auth).json()["experiment"] is None
        assert api.post(path + "/chat", headers=auth, json={"message": "Test reply"}).status_code == 503
        case = api.get(path, headers=auth).json()
        assert case["experiment"] == {"variant": "expert", "mode": "flagsmith", "exposed": True}
        assert not case["messages"]


@pytest.mark.parametrize(("variant", "exposed", "show_tips"), [
    ("control", True, False),
    ("expert", False, False),
    ("expert", True, True),
])
def test_optional_preparation_is_gated_by_exposed_expert_assignment(tmp_path, variant, exposed, show_tips):
    assignments = []
    model_reports = []

    class Experiment:
        mode = "flagsmith"

        def assignment_for_case(self, case_id):
            assignments.append(case_id)
            return {"variant": variant, "mode": self.mode, "exposed": exposed}

    class Provider:
        mode = "gemini"

        def consult(self, report, _history, _message):
            model_reports.append(report)
            return {"answer": "Compare your records.", "mode": self.mode, "source_ids": []}

    app = create_app(tmp_path / "arms.sqlite3", today=lambda: date(2026, 11, 28),
                     provider=Provider(), experiment=Experiment())
    with TestClient(app) as api:
        session = api.post("/api/cases", json={
            "synthetic": True,
            "enroll_experiment": True,
            "fields": {"application_type": "fresh", "scheme": "normal", "date_of_birth": "2001-04-19"},
        }).json()
        path = f"/api/cases/{session['id']}"
        auth = {"Authorization": f"Bearer {session['token']}"}
        before = api.get(path + "/report", headers=auth).json()
        assert before["recommendations"] == [] and assignments == []
        assert api.post(path + "/chat", headers=auth, json={"message": "What should I bring?"}).status_code == 200
        after = api.get(path + "/report", headers=auth).json()
        assert after == model_reports[0]
        tips = after.pop("recommendations")
        expected_tips = ["birth-record-backup"] if show_tips else []
        assert [tip["id"] for tip in tips] == expected_tips
        assert all(tip["classification"] == "patrapilot_recommendation" for tip in tips)
        before.pop("recommendations")
        assert after == before
        assert assignments == [session["id"]]


@pytest.mark.parametrize(("dob", "has_backup", "group_id"), [
    ("2001-04-19", True, "fresh-dob-pre-cutoff"),
    ("2023-10-01", False, "fresh-dob-from-cutoff"),
])
def test_fixture_expert_birth_backup_needs_an_official_dob_alternative(
        tmp_path, monkeypatch, dob, has_backup, group_id):
    monkeypatch.setenv("PATRA_ENV", "development")
    monkeypatch.setenv("PATRA_REAL_DOCUMENTS_ENABLED", "1")
    monkeypatch.setenv("PATRA_PRIVACY_REVIEWED", "1")
    app = create_app(tmp_path / "fixture.sqlite3", today=lambda: date(2026, 11, 28),
                     experiment=ExperimentClient(mode="fixture", fixture_variant="expert"))
    fields = tatkaal_clear_fields(dob, applicant_name="Synthetic Applicant Cedar")
    with TestClient(app) as api:
        path, auth = create(api, fields)
        assert api.get(path + "/report", headers=auth).json()["recommendations"] == []
        session = api.post("/api/cases", json={"synthetic": True, "fields": fields}).json()
        path = f"/api/cases/{session['id']}"
        auth = {"Authorization": f"Bearer {session['token']}"}
        upload(api, path, auth, specimen("MATRICULATION CERTIFICATE", "Applicant Name: Synthetic Applicant Birch"))
        report = api.get(path + "/report", headers=auth).json()
        ids = {tip["id"] for tip in report["recommendations"]}
        assert "applicant-name-backup" in ids
        assert ("birth-record-backup" in ids) == has_backup
        assert ("minor-photo-name-backup" in ids) == (not has_backup)
        assert any(group["id"] == group_id for group in report["requirements"])
        chat = api.post(path + "/chat", headers=auth, json={"message": "What should I check about my name?"})
        assert chat.status_code == 200
        assert "Optional preparation from PatraPilot" in chat.json()["answer"]
        assert chat.json()["experiment"] is None


def test_local_expert_preview_serves_tips_for_an_ordinary_case(tmp_path, monkeypatch):
    monkeypatch.setenv("PATRA_LOCAL_EXPERT_PREVIEW", "1")
    app = create_app(tmp_path / "preview.sqlite3", provider=LocalChecklist(),
                     experiment=ExperimentClient())
    with TestClient(app) as api:
        health = api.get("/api/health").json()
        assert health["local_expert_preview"] is True
        assert health["provider_mode"] == "deterministic"
        assert health["experiment_mode"] == "unconfigured"
        rejected = api.post("/api/cases", json={"synthetic": True, "enroll_experiment": True})
        assert rejected.status_code == 422
        path, auth = create(api, {"application_type": "fresh", "scheme": "normal", "date_of_birth": "2001-04-19"})
        report = api.get(path + "/report", headers=auth).json()
        assert [tip["id"] for tip in report["recommendations"]] == ["birth-record-backup"]
        result = api.post(path + "/chat", headers=auth,
                          json={"message": "Can a flight ticket prove where I lived in India?"})
        assert "Optional preparation from PatraPilot" in result.json()["answer"]
        assert result.json()["experiment"] is None


def test_unconfigured_product_default_keeps_optional_safety_tips_separate_from_requirements(tmp_path):
    with TestClient(create_app(tmp_path / "optional-guidance.sqlite3", experiment=ExperimentClient())) as api:
        path, auth = create(api, {"application_type": "fresh", "scheme": "normal", "date_of_birth": "1986-02-01"})
        report = api.get(path + "/report", headers=auth).json()
        assert not any(tip["id"] == "address-timeline-backup" for tip in report["recommendations"])
        assert all(tip["classification"] == "patrapilot_recommendation" for tip in report["recommendations"])
        assert not any(group.get("classification") == "patrapilot_recommendation" for group in report["requirements"])


@pytest.mark.parametrize(("dob", "application_type", "expected_backup"), [
    ("2001-01-01", "fresh", True),
    ("2023-09-30", "fresh", True),
    ("2000-12-31", "fresh", False),
    ("2023-10-01", "fresh", False),
    ("2001-01-01", "reissue", False),
])
def test_birth_record_backup_is_optional_and_scoped_to_fresh_alternative_dob_cases(
        client, dob, application_type, expected_backup):
    path, auth = create(client, {
        "application_type": application_type,
        "scheme": "normal",
        "date_of_birth": dob,
        "citizenship_basis": "birth",
    })
    report = client.get(path + "/report", headers=auth).json()
    tips = [item for item in report["recommendations"] if item["id"] == "birth-record-backup"]
    groups = [item for item in report["requirements"] if item["purpose"] == "date_of_birth"]

    assert bool(tips) is expected_backup
    assert all(item["classification"] == "patrapilot_recommendation" for item in tips)
    assert all(item.get("classification") != "patrapilot_recommendation" for item in report["requirements"])
    if expected_backup:
        answer = client.post(path + "/chat", headers=auth,
                             json={"message": "Is a birth certificate mandatory for everyone born after 2000?"})
        assert answer.status_code == 200
        assert "Optional preparation from PatraPilot" in answer.json()["answer"]
    elif dob == "2023-10-01" and application_type == "fresh":
        answer = client.post(path + "/chat", headers=auth,
                             json={"message": "Is a birth certificate mandatory for everyone born after 2000?"})
        assert answer.status_code == 200
        assert "Optional preparation from PatraPilot" not in answer.json()["answer"]
    if expected_backup:
        assert len(groups) == 1
        assert groups[0]["id"] == "fresh-dob-pre-cutoff"
        assert groups[0]["operator"] == "any"
        assert len(groups[0]["options"]) == 7
    elif dob == "2023-10-01" and application_type == "fresh":
        assert len(groups) == 1
        assert groups[0]["id"] == "fresh-dob-from-cutoff"
        assert groups[0]["operator"] == "all"


@pytest.mark.parametrize(("provider", "experiment"), [
    (SimpleNamespace(mode="gemini"), ExperimentClient()),
    (LocalChecklist(), SimpleNamespace(mode="flagsmith")),
])
def test_local_expert_preview_refuses_external_modes(tmp_path, monkeypatch, provider, experiment):
    monkeypatch.setenv("PATRA_LOCAL_EXPERT_PREVIEW", "1")
    app = create_app(tmp_path / "preview.sqlite3", provider=provider, experiment=experiment)
    with pytest.raises(RuntimeError, match="requires deterministic consultation and unconfigured experiments"):
        with TestClient(app):
            pytest.fail("Preview must refuse startup.")
