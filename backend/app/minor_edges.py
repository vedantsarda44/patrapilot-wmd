"""Evidence-backed partial rules for common fresh Normal minor cases."""

from __future__ import annotations

import copy
import json
from pathlib import Path


_DATA_PATH = Path(__file__).resolve().parents[2] / "knowledge" / "minor_edges.json"
_DATA = json.loads(_DATA_PATH.read_text(encoding="utf-8-sig"))


def minor_edge(facts: dict) -> dict | None:
    """Return a partial minor branch, its reviewable groups and unresolved intake fields.

    ``facts`` uses the normalized profile values supplied to ``Knowledge.report``.
    The common branch is deliberately limited to ordinary domestic Normal fresh
    applications. Special family circumstances and unverified facts stay partial.
    """
    conditions = _DATA["conditions"]
    age = facts.get("age")
    if (facts.get("application_type") != conditions["application_type"] or
            facts.get("scheme") != conditions["scheme"] or
            not isinstance(age, int) or age >= conditions["age"]["lt"]):
        return None

    fields = _DATA["fields"]
    values = _DATA["values"]
    sources = list(_DATA["source_ids"])
    gaps = []
    questions = []

    citizenship = facts.get(fields["citizenship"])
    if citizenship not in {"birth", "registration", "naturalisation", "other"}:
        questions.append(fields["citizenship"])
        gaps.append(_DATA["gaps"]["confirm_inputs"])
        return _result([], gaps, sources, questions)
    if citizenship != "birth":
        gaps.append(_DATA["gaps"]["citizenship"])
        return _result([], gaps, sources, questions)

    situation = facts.get(fields["situation"])
    known_situations = {values["ordinary_situation"], *_DATA["special_situations"]}
    if situation not in known_situations or situation == values["unknown"]:
        questions.append(fields["situation"])
        gaps.append(_DATA["gaps"]["confirm_inputs"])
        return _result([], gaps, sources, questions)
    if situation != values["ordinary_situation"]:
        gaps.append(_DATA["gaps"]["special_situation"])
        return _result([], gaps, sources, questions)

    consent_field = fields["consent"]
    consent = facts.get(consent_field)
    if consent in {None, "", values["unknown"]}:
        questions.append(consent_field)
        gaps.append(_DATA["gaps"]["confirm_inputs"])
        return _result([], gaps, sources, questions)
    if consent not in {values["both_consent"], values["one_parent_not_consented"], values["consent_not_possible"]}:
        questions.append(consent_field)
        gaps.append(_DATA["gaps"]["confirm_inputs"])
        return _result([], gaps, sources, questions)
    if consent == values["consent_not_possible"]:
        gaps.append(_DATA["gaps"]["consent"])
        return _result([], gaps, sources, questions)

    if age >= 15:
        validity_field = fields["validity"]
        validity = facts.get(validity_field)
        if validity in {None, "", values["unknown"]}:
            questions.append(validity_field)
            gaps.append(_DATA["gaps"]["confirm_inputs"])
            return _result([], gaps, sources, questions)
        if validity == values["full_validity"]:
            gaps.append(_DATA["gaps"]["full_validity"])
            return _result([], gaps, sources, questions)
        if validity != values["short_validity"]:
            questions.append(validity_field)
            gaps.append(_DATA["gaps"]["confirm_inputs"])
            return _result([], gaps, sources, questions)

    passport_field = fields["parent_passport"]
    passport_status = facts.get(passport_field)
    if passport_status in {None, "", values["unknown"]}:
        questions.append(passport_field)
        gaps.append(_DATA["gaps"]["confirm_inputs"])
        return _result([], gaps, sources, questions)
    if passport_status not in {values["valid_parent_passport"], values["no_parent_passport"]}:
        questions.append(passport_field)
        gaps.append(_DATA["gaps"]["passport_status"])
        return _result([], gaps, sources, questions)

    group_ids = ["parent_address", "annexure_d" if consent == values["both_consent"] else "annexure_c"]
    if passport_status == values["valid_parent_passport"]:
        group_ids.append("parent_passport_copy")
    else:
        gaps.append(_DATA["gaps"]["post_pv"])
    gaps.append(_DATA["gaps"]["common_partial"])
    if consent == values["one_parent_not_consented"]:
        gaps.append(_DATA["gaps"]["one_parent_branch"])

    groups = [copy.deepcopy(_DATA["groups"][group_id]) for group_id in group_ids]
    return _result(groups, gaps, sources, questions)


def _result(groups: list[dict], gaps: list[str], source_ids: list[str], questions: list[str]) -> dict:
    return {
        "scope": "partial",
        "groups": groups,
        "gaps": list(dict.fromkeys(gaps)),
        "source_ids": source_ids,
        "questions": list(dict.fromkeys(questions)),
    }
