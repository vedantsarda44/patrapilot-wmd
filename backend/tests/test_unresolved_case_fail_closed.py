from datetime import date
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PATRA_ENV", "development")
    monkeypatch.delenv("PATRA_REAL_DOCUMENTS_ENABLED", raising=False)
    monkeypatch.delenv("PATRA_PRIVACY_REVIEWED", raising=False)
    with TestClient(create_app(
        tmp_path / "cases.sqlite3",
        today=lambda: date(2026, 11, 28),
        experiment=SimpleNamespace(mode="unconfigured"),
    )) as api:
        yield api


def report_for(client, fields):
    created = client.post("/api/cases", json={"fields": fields})
    assert created.status_code == 201, created.text
    case = created.json()
    path = f"/api/cases/{case['id']}"
    auth = {"Authorization": f"Bearer {case['token']}"}
    response = client.get(path + "/report", headers=auth)
    assert response.status_code == 200, response.text
    return response.json()


def clear_tatkaal_fields(dob):
    return {
        "date_of_birth": dob,
        "application_type": "fresh",
        "scheme": "tatkaal",
        "applicant_name_change": "no",
        "rpo_address_jurisdiction": "inside",
        "tatkaal_background_screen": "no",
        "tatkaal_origin_screen": "no",
        "tatkaal_fresh_category_screen": "no",
        "citizenship_basis": "birth",
        "non_ecr": "no",
    }


def test_foreign_parent_adoption_shows_source_conflict_without_a_case_checklist(client):
    report = report_for(client, {
        "date_of_birth": "2014-06-15",
        "application_type": "fresh",
        "scheme": "normal",
        "citizenship_basis": "birth",
        "minor_situation": "adopted",
        "minor_adoption_route": "adopted by foreign parents",
    })

    assert report["scope"] == "partial"
    assert not any(group["id"].startswith("minor-adoption-") for group in report["requirements"])
    conflict = next(item for item in report["appointment"] if "lists differ" in item["text"])
    assert "neither omitted item is a waiver" in conflict["text"]
    assert {source["id"] for source in conflict["sources"]} == {"GOV-02", "GOV-03"}


def test_tatkaal_name_change_withholds_checklist_and_routes_conflicting_sources(client):
    fields = clear_tatkaal_fields("1990-02-14")
    fields["applicant_name_change"] = "yes"
    report = report_for(client, fields)

    assert report["scope"] == "partial"
    assert not any(group["purpose"] == "tatkaal_additional_documents" for group in report["requirements"])
    conflict = next(item for item in report["eligibility"]
                    if item["status"] == "source_conflict_requires_confirmation")
    assert {source["id"] for source in conflict["sources"]} == {"GOV-02", "GOV-05", "GOV-20"}


def test_exactly_18_tatkaal_report_keeps_operational_gap_visible(client):
    report = report_for(client, clear_tatkaal_fields("2008-11-28"))

    assert report["scope"] == "partial"
    notice = next(text for text in report["coverage_gaps"] if "exactly 18" in text)
    assert "unstated" in notice
    assert "Confirm the operational treatment" in notice
    assert report["eligibility"] == []
    assert {"GOV-05", "GOV-18", "GOV-19", "GOV-20"} <= set(report["coverage_gap_source_ids"])


@pytest.mark.parametrize("basis", ["income_tax", "spouse_of_gazetted_servant"],
                         ids=["tax-route", "family-route"])
def test_unimplemented_non_ecr_tax_and_family_routes_are_referred(client, basis):
    report = report_for(client, {
        "date_of_birth": "1980-06-15",
        "application_type": "fresh",
        "scheme": "normal",
        "employment_type": "other",
        "citizenship_basis": "birth",
        "non_ecr": "yes",
        "non_ecr_basis": basis,
    })

    assert report["scope"] == "partial"
    assert not any(group["purpose"] == "non_ecr" for group in report["requirements"])
    assert any("qualifying category" in gap for gap in report["coverage_gaps"])
    assert "GOV-09" in {source["id"] for source in report["official_help"]}


def test_same_address_due_to_expire_reissue_keeps_both_sources_in_conflict(client):
    report = report_for(client, {
        "date_of_birth": "1982-02-14",
        "application_type": "reissue",
        "scheme": "normal",
        "employment_type": "other",
        "reissue_reason": "due to expire",
        "particulars_changed": "no",
        "address_changed": "no",
        "expiry_over_three_years": "no",
        "non_ecr": "yes",
    })

    assert report["scope"] == "partial"
    assert not any(group["purpose"] == "present_address" for group in report["requirements"])
    assert any("Source conflict for this tested profile" in gap for gap in report["coverage_gaps"])
    assert any("Optional precaution" in gap and "not marking it mandatory" in gap
               for gap in report["coverage_gaps"])
    assert {"GOV-02", "GOV-24"} <= {source["id"] for source in report["official_help"]}
