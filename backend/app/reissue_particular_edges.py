"""Source-backed reference cards for non-name Reissue particulars rows."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path


_DATA_PATH = Path(__file__).resolve().parents[2] / "knowledge" / "reissue_particular_routes.json"
_DATA = json.loads(_DATA_PATH.read_text(encoding="utf-8-sig"))


def reissue_particular_guidance(facts: dict) -> list[dict]:
    """Select booklet rows for reference; never creates a required-document rule."""
    if not isinstance(facts, dict) or facts.get("application_type") != "reissue":
        return []

    selected = facts.get("reissue_particular_change_type")
    result = []
    if facts.get("particulars_changed") == "yes":
        names_clear = (facts.get("applicant_name_change") == "no"
                       and facts.get("relative_name_change") == "no")
        if selected in _DATA["routes"]:
            route = _DATA["routes"][selected]
            result.append({"id": selected, **deepcopy(route)})
        elif selected == "multiple or unsure" or selected is None or (names_clear and selected == "no additional change"):
            result.append({"id": "reissue_particular_unclassified", **deepcopy(_DATA["unclassified"])})
    reason = facts.get("reissue_reason")
    ordinary_reissue = reason in {
        "expiry", "expired", "due to expire", "validity expired within 3 years",
        "validity expired within 3 years due to expire", "validity expired more than 3 years ago",
        "short validity", "exhausted pages",
    }
    if ordinary_reissue and facts.get("address_changed") == "yes":
        result.append({"id": "reissue_current_address", **deepcopy(_DATA["routes"]["current address"])})

    seen = set()
    return [item for item in result if not (item["id"] in seen or seen.add(item["id"]))]
