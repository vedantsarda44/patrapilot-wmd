from datetime import date
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(
        tmp_path / "cases.sqlite3",
        today=lambda: date(2026, 12, 5),
        experiment=SimpleNamespace(mode="unconfigured"),
    )) as api:
        yield api


def report_for(client, **overrides):
    fields = {
        "applicant_name": "Asha Sample",
        "date_of_birth": "1980-06-15",
        "application_type": "reissue",
        "scheme": "normal",
        "present_address": "10 Fictional Lane, Example Nagar",
        "employment_type": "other",
        "reissue_reason": "other",
        "address_changed": "no",
        "particulars_changed": "yes",
        "applicant_name_change": "no",
        "relative_name_change": "no",
        "reissue_particular_change_type": "date_of_birth",
    }
    fields.update(overrides)
    created = client.post("/api/cases", json={"fields": fields})
    assert created.status_code == 201, created.text
    case = created.json()
    response = client.get(
        f"/api/cases/{case['id']}/report",
        headers={"Authorization": f"Bearer {case['token']}"},
    )
    assert response.status_code == 200, response.text
    return response.json()


def guidance(report, route_id=None):
    items = report["reissue_particular_guidance"]
    return next(item for item in items if route_id is None or item["id"] == route_id)


def test_dob_change_is_a_separate_reference_with_only_conditional_order(client):
    report = report_for(client)

    item = guidance(report)
    assert item["title"] == "Reissue · E.9 change or correction of date of birth"
    assert "more than two years or documents conflict" in item["text"]
    assert "document 42" in item["text"] and "does not list document 42" in item["text"]
    assert {source["id"] for source in item["sources"]} == {"GOV-02", "GOV-05"}
    assert report["scope"] == "out_of_scope"
    assert report["requirements"] == []


def test_place_of_birth_state_and_country_conditions_stay_distinct(client):
    report = report_for(client, reissue_particular_change_type="place_of_birth")

    item = guidance(report)
    assert "State or Country boundary" in item["text"]
    assert "country boundary" in item["text"] and "document 7" in item["text"]


def test_non_name_route_can_coexist_with_applicant_name_change(client):
    report = report_for(
        client,
        applicant_name_change="yes",
        reissue_name_change_type="major_change",
        reissue_particular_change_type="date_of_birth",
    )

    assert guidance(report)["title"] == "Reissue · E.9 change or correction of date of birth"
    assert report["name_change_guidance"][0]["id"] == "reissue_major"


def test_claiming_no_other_change_when_names_are_unchanged_stays_unclassified(client):
    report = report_for(client, reissue_particular_change_type="no_additional_change")

    assert guidance(report)["id"] == "reissue_particular_unclassified"
    assert "If more than one change applies" in guidance(report)["text"]


def test_correcting_particulars_answer_clears_a_stale_non_name_route(client):
    report = report_for(
        client,
        particulars_changed="no",
        reissue_particular_change_type="date_of_birth",
    )

    assert report["reissue_particular_guidance"] == []


@pytest.mark.parametrize(
    ("route", "row", "status"),
    [
        ("sex", "E.7", "published_exclusion_matches_confirmed_fact"),
        ("appearance", "E.8", "official_confirmation_required"),
        ("date_of_birth", "E.9", "official_confirmation_required"),
        ("place_of_birth", "E.10", "official_confirmation_required"),
        ("signature", "E.12", "published_exclusion_matches_confirmed_fact"),
    ],
)
def test_tatkaal_change_row_never_shows_extra_count(route, row, status, client):
    report = report_for(
        client,
        scheme="tatkaal",
        reissue_reason="expiry",
        expiry_over_three_years="no",
        reissue_particular_change_type=route,
        rpo_address_jurisdiction="inside",
        tatkaal_background_screen="no",
        tatkaal_origin_screen="no",
        tatkaal_reissue_change_screen="no",
    )

    assert not any(item["purpose"] == "tatkaal_additional_documents" for item in report["requirements"])
    assert report["eligibility"][0]["status"] == status
    assert row in report["eligibility"][0]["text"]


def test_tatkaal_ecr_deletion_row_keeps_its_own_non_ecr_guidance_and_count(client):
    report = report_for(
        client,
        scheme="tatkaal",
        reissue_reason="expiry",
        expiry_over_three_years="no",
        reissue_particular_change_type="ecr_deletion",
        rpo_address_jurisdiction="inside",
        tatkaal_background_screen="no",
        tatkaal_origin_screen="no",
        tatkaal_reissue_change_screen="no",
    )

    item = guidance(report)
    assert item["title"] == "Reissue · E.15 ECR deletion"
    assert "one applicable Non-ECR category" in item["text"]
    assert {source["id"] for source in item["sources"]} == {"GOV-02", "GOV-09"}
    assert any(group["purpose"] == "tatkaal_additional_documents" for group in report["requirements"])


def test_tatkaal_hides_count_until_non_name_reissue_row_is_selected(client):
    report = report_for(
        client,
        scheme="tatkaal",
        reissue_reason="expiry",
        expiry_over_three_years="no",
        reissue_particular_change_type=None,
        rpo_address_jurisdiction="inside",
        tatkaal_background_screen="no",
        tatkaal_origin_screen="no",
        tatkaal_reissue_change_screen="no",
    )

    assert not any(group["purpose"] == "tatkaal_additional_documents" for group in report["requirements"])
    assert "reissue_particular_change_type" in {item["field"] for item in report["questions"]}


def test_address_row_clarifies_the_one_year_form_history_without_inventing_monthly_proof(client):
    report = report_for(
        client,
        reissue_reason="expiry",
        expiry_over_three_years="no",
        particulars_changed="no",
        reissue_particular_change_type=None,
        address_changed="yes",
    )

    item = guidance(report, "reissue_current_address")
    assert "regardless of how long" in item["text"]
    assert "all places of stay during the previous year" in item["text"]
    assert "not a 12-month utility-bill requirement" in item["text"]
    assert any(item["id"] == "address-timeline-backup" for item in report["recommendations"])
