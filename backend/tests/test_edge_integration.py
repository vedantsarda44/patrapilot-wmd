from datetime import date
from types import SimpleNamespace

import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend.app.main import UPLOAD_NOTICE_VERSION, create_app


def specimen(*rows):
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((50, 55), "FICTIONAL TRAINING SPECIMEN - NOT FOR OFFICIAL USE", fontsize=10)
        for index, row in enumerate(rows, start=1):
            page.insert_text((50, 76 + 18 * index), row, fontsize=11)
        return pdf.tobytes()


@pytest.fixture
def client(tmp_path, monkeypatch):
    # All uploaded files in this integration suite are fictional fixtures.
    monkeypatch.setenv("PATRA_ENV", "development")
    monkeypatch.setenv("PATRA_REAL_DOCUMENTS_ENABLED", "1")
    monkeypatch.setenv("PATRA_PRIVACY_REVIEWED", "1")
    with TestClient(create_app(
        tmp_path / "cases.sqlite3",
        today=lambda: date(2026, 11, 28),
        experiment=SimpleNamespace(mode="unconfigured"),
    )) as api:
        yield api


def create(client, fields):
    response = client.post("/api/cases", json={"fields": fields})
    assert response.status_code == 201, response.text
    body = response.json()
    return f"/api/cases/{body['id']}", {"Authorization": f"Bearer {body['token']}"}


def patch_profile(client, path, auth, fields):
    response = client.patch(path + "/profile", headers=auth, json={"fields": fields})
    assert response.status_code == 200, response.text
    return client.get(path + "/report", headers=auth).json()


def upload(client, path, auth, document_type, *rows):
    response = client.post(
        path + "/documents",
        headers=auth,
        data={"document_type": document_type, "upload_notice_acknowledged": "true",
              "upload_notice_version": UPLOAD_NOTICE_VERSION},
        files={"file": ("fictional-specimen.pdf", specimen(*rows), "application/pdf")},
    )
    assert response.status_code == 201, response.text
    return response.json()


def requirements_by_id(report):
    return {group["id"]: group for group in report["requirements"]}


def minor_fields(**overrides):
    fields = {
        "applicant_name": "Asha Sample",
        "date_of_birth": "2012-06-15",
        "application_type": "fresh",
        "scheme": "normal",
        "present_address": "10 Fictional Lane, Example Nagar",
        "citizenship_basis": "birth",
        "applicant_name_change": "no",
        "minor_situation": "ordinary",
        "minor_parental_consent": "both parents consent",
        "minor_parent_passport_status": "at least one parent has a valid passport with spouse name endorsed",
    }
    return {**fields, **overrides}


def lost_fields(**overrides):
    fields = {
        "applicant_name": "Asha Sample",
        "date_of_birth": "1980-06-15",
        "application_type": "reissue",
        "scheme": "normal",
        "present_address": "10 Fictional Lane, Example Nagar",
        "reissue_reason": "lost",
        "address_changed": "no",
        "particulars_changed": "no",
        "old_passport_copy_available": "no",
    }
    return {**fields, **overrides}


def adult_non_ecr_fields(dob, basis="age over 50", scheme="normal"):
    return {
        "applicant_name": "Asha Sample",
        "date_of_birth": dob,
        "application_type": "fresh",
        "scheme": scheme,
        "present_address": "10 Fictional Lane, Example Nagar",
        "employment_type": "other",
        "citizenship_basis": "birth",
        "non_ecr": "yes",
        "non_ecr_basis": basis,
        "applicant_name_change": "no",
        "rpo_address_jurisdiction": "inside",
    }


@pytest.mark.parametrize("scheme", ["normal", "tatkaal"])
def test_non_ecr_age_over_50_requires_age_51_or_older(client, scheme):
    path, auth = create(client, adult_non_ecr_fields("1976-11-28", "above the age of 50", scheme))
    report = client.get(path + "/report", headers=auth).json()

    assert not any(group["id"] == "fresh-non-ecr-age-over-50" for group in report["requirements"])
    assert any("age 50 or below" in gap for gap in report["coverage_gaps"])


@pytest.mark.parametrize("document_type", ["birth_certificate", "matriculation_certificate"])
def test_non_ecr_age_over_50_shows_official_alternatives_for_age_51(client, document_type):
    path, auth = create(client, adult_non_ecr_fields("1975-11-28", "above the age of 50"))
    initial = client.get(path + "/report", headers=auth).json()
    group = next(item for item in initial["requirements"] if item["id"] == "fresh-non-ecr-age-over-50")

    assert group["operator"] == "any"
    assert group["minimum"] == 1
    assert [option["type"] for option in group["options"]] == ["birth_certificate", "matriculation_certificate"]
    assert [source["id"] for source in group["sources"]] == ["GOV-09"]

    certificate = upload(client, path, auth, document_type,
                         "Certificate of Age", "Applicant Name: Asha Sample", "Date of Birth: 1975-11-28")
    assert certificate["type"] == document_type
    report = client.get(path + "/report", headers=auth).json()
    group = next(item for item in report["requirements"] if item["id"] == "fresh-non-ecr-age-over-50")
    option = next(item for item in group["options"] if item["type"] == document_type)

    assert option["uploads"][0]["status"] == "needs_review"
    assert group["status"] == "review_uploads"


@pytest.mark.parametrize(("basis", "group_id", "document_type"), [
    ("diploma", "fresh-non-ecr-diploma-holder", "diploma_pass_certificate"),
    ("nursing", "fresh-non-ecr-nursing-qualification", "nursing_certificate"),
    ("professional_degree", "fresh-non-ecr-professional-degree-holder", "professional_degree_certificate"),
    ("permanent_immigration_visa", "fresh-non-ecr-permanent-immigration-visa-holder", "immigration_visa"),
    ("overseas_stay_over_three_years", "fresh-non-ecr-overseas-stay-over-three-years", "passport_pages_travel_history"),
    ("seaman_cdc", "fresh-non-ecr-seaman-cdc-holder", "continuous_discharge_certificate"),
])
def test_fresh_non_ecr_self_only_routes_show_manual_review_evidence(client, basis, group_id, document_type):
    path, auth = create(client, adult_non_ecr_fields("1980-11-28", basis))
    initial = client.get(path + "/report", headers=auth).json()
    group = next(item for item in initial["requirements"] if item["id"] == group_id)

    assert group["source_ids"] == ["GOV-09"]
    assert group["options"][0]["type"] == document_type
    assert group["options"][0]["manual_review"] is True
    assert any(phrase in group["note"].lower() for phrase in (
        "does not verify", "does not assess", "does not decide eligibility", "does not calculate"
    ))
    if basis == "overseas_stay_over_three_years":
        assert group["operator"] == "all"
        assert [item["type"] for item in group["options"]] == [
            "passport_pages_travel_history", "overseas_travel_statement"
        ]
        assert "does not replace present-address proof" in group["note"].lower()

    upload(client, path, auth, document_type,
           "Sample credential", "Applicant Name: Asha Sample", "Qualification details: sample only")
    report = client.get(path + "/report", headers=auth).json()
    group = next(item for item in report["requirements"] if item["id"] == group_id)
    option = next(item for item in group["options"] if item["type"] == document_type)

    assert option["uploads"][0]["status"] == "needs_review"
    assert group["status"] == "review_uploads"


def test_other_non_ecr_basis_stays_referred_without_a_guessed_document_group(client):
    path, auth = create(client, adult_non_ecr_fields("1980-11-28", "another_basis"))
    report = client.get(path + "/report", headers=auth).json()

    assert not any(group["purpose"] == "non_ecr" for group in report["requirements"])
    assert any("qualifying category" in gap for gap in report["coverage_gaps"])


def test_normal_fresh_minor_keeps_dob_group_and_adds_grounded_minor_rows(client):
    path, auth = create(client, minor_fields())
    report = client.get(path + "/report", headers=auth).json()

    groups = requirements_by_id(report)
    assert report["scope"] == "partial"
    assert "fresh-dob-pre-cutoff" in groups
    assert {
        "minor-parent-present-address",
        "minor-annexure-d-both-parents",
        "minor-parent-passport-copy",
    } <= set(groups)
    assert {group["purpose"] for group in report["requirements"]} >= {
        "date_of_birth", "present_address", "minor_consent", "parent_passport"
    }
    assert not report["questions"]
    assert all(group["sources"] for group in report["requirements"])
    assert "GOV-10" in {source["id"] for source in report["official_help"]}
    assert any("one parent carrying both parents' passports" in item["text"] for item in report["appointment"])
    assert any("GOV-22" in {source["id"] for source in item["sources"]} for item in report["appointment"])


def test_minor_passport_without_spouse_endorsement_shows_marriage_certificate_option(client):
    path, auth = create(client, minor_fields(
        minor_parent_passport_status="a parent has a valid passport but spouse name is not endorsed",
    ))
    report = client.get(path + "/report", headers=auth).json()
    group = requirements_by_id(report)["minor-parent-passport-spouse-name-evidence"]
    assert group["operator"] == "any"
    assert {option["type"] for option in group["options"]} == {"parent_passport", "marriage_certificate"}
    assert {source["id"] for source in group["sources"]} == {"GOV-02"}


def test_indian_adoption_branch_has_source_linked_partial_checklist(client):
    path, auth = create(client, minor_fields(
        minor_situation="adopted",
        minor_adoption_route="adopted by indian parents",
        minor_parent_passport_status="neither parent has a valid passport",
    ))
    report = client.get(path + "/report", headers=auth).json()
    groups = requirements_by_id(report)
    assert report["scope"] == "partial"
    assert {
        "fresh-dob-pre-cutoff",
        "minor-adoption-present-address",
        "minor-adoption-annexure-d-both-parents",
        "minor-adoption-evidence-indian-parents",
    } <= set(groups)
    assert "minor-adoption-parent-passport-document-24" not in groups
    assert not report["questions"]
    assert all(group["sources"] for group in report["requirements"])
    assert {source["id"] for source in report["official_help"]} >= {"GOV-02", "GOV-03"}
    assert any("conditional passport item is separate from adopter-parent address proof" in item["text"]
               for item in report["appointment"])
    attendance = next(item for item in report["appointment"]
                      if any(source["id"] == "GOV-22" for source in item["sources"]))
    assert "does not establish why a particular PSK asked" in attendance["text"]


def test_adoption_route_question_and_foreign_source_conflict_are_preserved(client):
    path, auth = create(client, minor_fields(minor_situation="adopted"))
    report = client.get(path + "/report", headers=auth).json()
    assert {item["field"] for item in report["questions"]} == {"minor_adoption_route"}
    assert not any(group["id"].startswith("minor-adoption-") for group in report["requirements"])

    foreign = patch_profile(client, path, auth, {"minor_adoption_route": "adopted by foreign parents"})
    assert foreign["scope"] == "partial"
    assert not any(group["id"].startswith("minor-adoption-") for group in foreign["requirements"])
    conflict = next(item for item in foreign["appointment"] if "lists differ" in item["text"])
    assert {source["id"] for source in conflict["sources"]} == {"GOV-02", "GOV-03"}
    assert any("foreign-parent adoption" in gap for gap in foreign["coverage_gaps"])


def test_adoption_nonconsent_is_referred_without_assuming_annexure_c(client):
    path, auth = create(client, minor_fields(
        minor_situation="adopted",
        minor_adoption_route="adopted by indian parents",
        minor_parental_consent="one parent did not consent",
    ))
    report = client.get(path + "/report", headers=auth).json()
    assert not any(group["id"].startswith("minor-adoption-") for group in report["requirements"])
    assert any("has not verified the adoption-specific non-consent route" in item["text"]
               for item in report["appointment"])


def test_adoption_document_types_are_accepted_without_auto_validation(client):
    path, auth = create(client, minor_fields(
        minor_situation="adopted",
        minor_adoption_route="adopted by indian parents",
        minor_parent_passport_status="neither parent has a valid passport",
    ))
    deed = upload(client, path, auth, "adoption_deed", "FICTIONAL ADOPTION DEED")
    declaration = upload(client, path, auth, "adoption_declaration", "FICTIONAL ADOPTION DECLARATION")
    assert deed["type"] == "adoption_deed"
    assert declaration["type"] == "adoption_declaration"
    assert deed["fields"] == {}
    assert declaration["fields"] == {}


def test_minor_full_validity_reports_pre_pv_clause_and_unresolved_validity_conflict(client):
    path, auth = create(client, minor_fields(
        date_of_birth="2010-06-15",
        minor_validity="full validity",
    ))
    report = client.get(path + "/report", headers=auth).json()

    assert report["scope"] == "partial"
    assert not any(group["id"].startswith("minor-") for group in report["requirements"])
    assert any("15–17-year-old seeking 10-year validity" in gap for gap in report["coverage_gaps"])
    note = next(item for item in report["appointment"] if "pre-PV basis" in item["text"])
    assert "does not settle the separate official validity-wording conflict" in note["text"]
    assert {source["id"] for source in note["sources"]} == {"GOV-16", "GOV-17", "GOV-23"}
    assert {source["id"] for source in report["official_help"]} >= {"GOV-16", "GOV-17", "GOV-23"}


def test_marriage_certificate_is_a_supported_upload_type(client):
    path, auth = create(client, minor_fields(
        minor_parent_passport_status="a parent has a valid passport but spouse name is not endorsed",
    ))
    certificate = upload(client, path, auth, "marriage_certificate", "FICTIONAL MARRIAGE CERTIFICATE")
    assert certificate["type"] == "marriage_certificate"


def test_minor_special_family_case_does_not_infer_annexure_c_or_d(client):
    path, auth = create(client, minor_fields(
        minor_situation="divorced parents",
        minor_parental_consent="one parent did not consent",
    ))
    report = client.get(path + "/report", headers=auth).json()

    assert report["scope"] == "partial"
    assert "fresh-dob-pre-cutoff" in requirements_by_id(report)
    assert not any(group["purpose"] == "minor_consent" for group in report["requirements"])
    assert any("separate minor-document row" in gap for gap in report["coverage_gaps"])


def test_divorced_parent_minor_without_custody_details_stays_partial(client):
    path, auth = create(client, minor_fields(
        minor_situation="divorced parents",
        minor_parental_consent="unsure",
    ))
    report = client.get(path + "/report", headers=auth).json()

    assert report["scope"] == "partial"
    assert {group["id"] for group in report["requirements"]} == {"fresh-dob-pre-cutoff"}
    assert not any(group["purpose"] in {"minor_consent", "parent_passport"} for group in report["requirements"])
    assert any("separate minor-document row" in gap for gap in report["coverage_gaps"])


def test_adult_on_eighteenth_birthday_uses_adult_profile_not_minor_edge(client):
    path, auth = create(client, {
        "applicant_name": "Asha Sample",
        "date_of_birth": "2008-11-28",
        "application_type": "fresh",
        "scheme": "normal",
        "present_address": "10 Fictional Lane, Example Nagar",
        "employment_type": "other",
        "citizenship_basis": "birth",
        "non_ecr": "no",
        "applicant_name_change": "no",
    })
    report = client.get(path + "/report", headers=auth).json()

    assert report["scope"] == "baseline"
    assert any(group["id"] == "fresh-dob-pre-cutoff" for group in report["requirements"])
    assert not any(group["id"].startswith("minor-") for group in report["requirements"])


def test_parent_passport_and_annexure_document_types_are_safe_and_accepted(client):
    path, auth = create(client, minor_fields())
    parent = upload(client, path, auth, "parent_passport", "Name: Parent Sample")
    assert parent["type"] == "parent_passport"
    assert parent["fields"].get("holder_name", {}).get("value") == "Parent Sample"
    assert "applicant_name" not in parent["fields"]

    annexure_c = upload(client, path, auth, "annexure_c", "FICTIONAL ANNEXURE C")
    annexure_d = upload(client, path, auth, "annexure_d", "FICTIONAL ANNEXURE D")
    assert annexure_c["type"] == "annexure_c"
    assert annexure_d["type"] == "annexure_d"

    report = client.get(path + "/report", headers=auth).json()
    assert not any(finding["field"] == "applicant_name" and
                   finding["right"].get("document_id") == parent["id"]
                   for finding in report["findings"])


def test_lost_reissue_uses_row_d_without_generic_old_passport_row(client):
    path, auth = create(client, lost_fields())
    report = client.get(path + "/report", headers=auth).json()

    groups = requirements_by_id(report)
    assert report["scope"] == "partial"
    assert {
        "reissue-lost-damaged-present-address",
        "reissue-lost-damaged-date-of-birth",
        "reissue-lost-stolen-police-report",
        "reissue-lost-damaged-annexure-f",
    } <= set(groups)
    assert "reissue-lost-stolen-prior-passport-copy" not in groups
    assert not any(group["purpose"] == "old_passport" for group in report["requirements"])
    assert {source["id"] for source in report["official_help"]} >= {"GOV-02", "GOV-04"}


def test_lost_reissue_copy_question_and_correction_only_adds_conditional_group(client):
    path, auth = create(client, lost_fields(old_passport_copy_available="unsure"))
    first = client.get(path + "/report", headers=auth).json()
    assert "reissue-lost-stolen-prior-passport-copy" not in requirements_by_id(first)
    assert {item["field"] for item in first["questions"]} == {"old_passport_copy_available"}
    assert "first two and last two pages" in first["questions"][0]["question"]

    corrected = patch_profile(client, path, auth, {"old_passport_copy_available": "yes"})
    assert "reissue-lost-stolen-prior-passport-copy" in requirements_by_id(corrected)
    assert not any(group["purpose"] == "old_passport" for group in corrected["requirements"])


def test_damaged_row_c_address_and_classification_corrections_reselect_branch(client):
    path, auth = create(client, lost_fields(
        reissue_reason="damaged",
        address_changed="unsure",
        passport_number_readable="yes",
        passport_name_legible="yes",
        passport_photo_intact="yes",
        passport_damaged_beyond_recognition="no",
    ))
    first = client.get(path + "/report", headers=auth).json()
    groups = requirements_by_id(first)
    assert first["scope"] == "partial"
    assert "reissue-damaged-recognizable-old-passport" in groups
    assert "reissue-lost-stolen-police-report" not in groups
    assert {item["field"] for item in first["questions"]} == {"address_changed"}

    with_address = patch_profile(client, path, auth, {"address_changed": "yes"})
    assert "reissue-lost-damaged-present-address" in requirements_by_id(with_address)
    assert "reissue-damaged-recognizable-old-passport" in requirements_by_id(with_address)
    assert "reissue-lost-stolen-police-report" not in requirements_by_id(with_address)

    conflicting = patch_profile(client, path, auth, {
        "passport_number_readable": "no",
        "passport_damaged_beyond_recognition": "no",
    })
    assert conflicting["scope"] == "partial"
    assert not conflicting["requirements"]
    assert any("intermediate case" in gap for gap in conflicting["coverage_gaps"])


def test_damaged_beyond_recognition_requires_explicit_classification_and_row_d(client):
    path, auth = create(client, lost_fields(
        reissue_reason="damaged beyond recognition",
        passport_number_readable="no",
        passport_name_legible="yes",
        passport_photo_intact="yes",
        passport_damaged_beyond_recognition="unsure",
    ))
    pending = client.get(path + "/report", headers=auth).json()
    assert pending["scope"] == "pending"
    assert not pending["requirements"]
    assert {item["field"] for item in pending["questions"]} == {"passport_damaged_beyond_recognition"}

    selected = patch_profile(client, path, auth, {"passport_damaged_beyond_recognition": "yes"})
    groups = requirements_by_id(selected)
    assert selected["scope"] == "partial"
    assert "reissue-lost-stolen-police-report" in groups
    assert "reissue-lost-damaged-present-address" in groups
    assert "reissue-damaged-recognizable-old-passport" not in groups
    assert "reissue-lost-stolen-prior-passport-copy" not in groups


def test_unknown_damage_legibility_stays_pending_without_reissue_documents(client):
    path, auth = create(client, lost_fields(
        reissue_reason="damaged",
        passport_number_readable="unsure",
        passport_name_legible="yes",
        passport_photo_intact="yes",
    ))
    report = client.get(path + "/report", headers=auth).json()

    assert report["scope"] == "pending"
    assert report["requirements"] == []
    assert {item["field"] for item in report["questions"]} == {"passport_number_readable"}


def test_correcting_damage_reason_removes_the_old_branch(client):
    path, auth = create(client, lost_fields(
        reissue_reason="damaged",
        address_changed="no",
        passport_number_readable="yes",
        passport_name_legible="yes",
        passport_photo_intact="yes",
        passport_damaged_beyond_recognition="no",
    ))
    first = client.get(path + "/report", headers=auth).json()
    assert "reissue-damaged-recognizable-old-passport" in requirements_by_id(first)

    corrected = patch_profile(client, path, auth, {
        "reissue_reason": "expiry",
        "expiry_over_three_years": "no",
    })
    assert corrected["scope"] == "baseline"
    assert not any(group["id"].startswith("reissue-") for group in corrected["requirements"])
    assert "expiry-old-passport" in requirements_by_id(corrected)


def test_correcting_profile_dob_clears_stale_supporting_document_mismatch(client):
    path, auth = create(client, {
        "applicant_name": "Asha Sample",
        "date_of_birth": "2001-04-19",
        "application_type": "fresh",
        "scheme": "normal",
        "present_address": "10 Fictional Lane, Example Nagar",
        "employment_type": "other",
        "citizenship_basis": "birth",
        "non_ecr": "no",
    })
    certificate = upload(client, path, auth, "matriculation_certificate",
                         "MATRICULATION CERTIFICATE", "Name: Asha Sample", "Date of Birth: 2001-04-20")
    before = client.get(path + "/report", headers=auth).json()
    assert any(finding["field"] == "date_of_birth" for finding in before["findings"])

    corrected = patch_profile(client, path, auth, {"date_of_birth": "2001-04-20"})

    assert not any(finding["field"] == "date_of_birth" for finding in corrected["findings"])
    assert corrected["profile"]["date_of_birth"]["value"] == "2001-04-20"
    assert next(group for group in corrected["requirements"] if group["purpose"] == "date_of_birth")["status"] == "candidate_documents_found"
