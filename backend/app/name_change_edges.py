"""Fail-closed, source-backed guidance for name-change rows in the official booklet."""

from __future__ import annotations

import json
from pathlib import Path


_DATA_PATH = Path(__file__).resolve().parents[2] / "knowledge" / "name_change_routes.json"
_DATA = json.loads(_DATA_PATH.read_text(encoding="utf-8-sig"))

_REISSUE_APPLICANT_ROUTES = {
    "marriage": "reissue_marriage",
    "divorce or separation": "reissue_divorce",
    "remarriage": "reissue_remarriage",
    "phonetic discrepancy": "reissue_phonetic",
    "major change": "reissue_major",
    "government employee": "reissue_government_employee",
    "spouse name addition": "reissue_spouse_addition",
}


def name_change_guidance(facts: dict) -> list[dict]:
    """Select official row explanations without validating uploaded evidence or eligibility."""
    application_type = facts.get("application_type")
    scheme = facts.get("scheme")
    applicant_change = facts.get("applicant_name_change") == "yes"
    relative_change = facts.get("relative_name_change") == "yes"
    if not (applicant_change or relative_change):
        return []

    if scheme == "tatkaal":
        selected_row = None
        if application_type == "fresh" and applicant_change:
            if facts.get("fresh_name_change_type") == "other change":
                selected_row = "fresh_general"
                route_id = "tatkaal_route_excluded"
            elif facts.get("fresh_name_change_type") == "marriage surname":
                selected_row = "fresh_marriage_surname"
                route_id = "tatkaal_route_conflict"
            else:
                route_id = "tatkaal_route_conflict"
        elif application_type == "reissue" and applicant_change and relative_change:
            # Multiple people/name changes in one application cannot safely be
            # collapsed to a single row-level Tatkaal exclusion.
            route_id = "tatkaal_route_conflict"
        elif application_type == "reissue":
            if applicant_change:
                selected_row = _REISSUE_APPLICANT_ROUTES.get(facts.get("reissue_name_change_type"))
            if relative_change:
                relative_type = facts.get("relative_name_change_type")
                relative_row = ("reissue_parent_name" if relative_type == "father or mother" else
                                "reissue_spouse_addition" if relative_type == "spouse"
                                and facts.get("reissue_name_change_type") == "spouse name addition" else None)
                selected_row = relative_row if selected_row is None else None
            if selected_row in {"reissue_major", "reissue_parent_name"}:
                route_id = "tatkaal_route_excluded"
            else:
                route_id = "tatkaal_route_conflict"
        else:
            route_id = "tatkaal_route_conflict"
        route_ids = [route_id]
    elif application_type == "fresh":
        age = facts.get("age")
        if not isinstance(age, int) or isinstance(age, bool):
            route_ids = ["fresh_unclassified"]
        elif age < 18:
            route_ids = ["fresh_minor"]
        else:
            change_type = facts.get("fresh_name_change_type")
            if change_type == "marriage surname":
                route_ids = ["fresh_marriage_surname"]
            elif change_type == "other change":
                route_ids = ["fresh_general"]
            else:
                route_ids = ["fresh_unclassified"]
    elif application_type == "reissue":
        route_ids = []
        if applicant_change:
            route_ids.append(_REISSUE_APPLICANT_ROUTES.get(
                facts.get("reissue_name_change_type"), "reissue_unclassified"
            ))
        if relative_change:
            relative_type = facts.get("relative_name_change_type")
            if relative_type == "father or mother":
                route_ids.append("reissue_parent_name")
            elif relative_type == "spouse" and facts.get("reissue_name_change_type") == "spouse name addition":
                route_ids.append("reissue_spouse_addition")
            else:
                route_ids.append("reissue_relative_unclear")
    else:
        route_ids = ["reissue_unclassified"]

    result = [
        {"id": route_id, **_DATA[route_id]}
        for route_id in dict.fromkeys(route_ids)
        if route_id in _DATA
    ]
    if scheme == "tatkaal" and result and selected_row:
        row = _DATA[selected_row]
        result[0]["title"] = f"{row['title']} · Tatkaal review"
        result[0]["text"] = f"Selected booklet row: {row['title']}. {result[0]['text']}"
    return result
