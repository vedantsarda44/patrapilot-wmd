"""Narrow, source-backed reissue edges outside the baseline expiry checklist."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import re


_DATA_PATH = Path(__file__).resolve().parents[2] / "knowledge" / "reissue_edges.json"
_DATA = json.loads(_DATA_PATH.read_text(encoding="utf-8-sig"))


def _value(value):
    return value.strip().casefold() if isinstance(value, str) else value


def _yes_no(value):
    value = _value(value)
    if value in {"yes", "y", "true"}:
        return "yes"
    if value in {"no", "n", "false"}:
        return "no"
    return None


def _reason(value):
    value = _value(value)
    if not isinstance(value, str):
        return None
    key = re.sub(r"[^a-z0-9]+", " ", value).strip()
    aliases = {re.sub(r"[^a-z0-9]+", " ", alias).strip(): branch
               for alias, branch in _DATA["reason_aliases"].items()}
    return aliases.get(key)


def _question(field):
    return {"field": field, "question": _DATA["questions"][field]}


def _result(scope, groups=None, gaps=None, questions=None):
    groups = deepcopy(groups or [])
    source_ids = list(_DATA["source_ids"])
    for group in groups:
        source_ids.extend(group.get("source_ids", []))
    return {
        "scope": scope,
        "groups": groups,
        "gaps": list(dict.fromkeys(gaps or [])),
        "source_ids": list(dict.fromkeys(source_ids)),
        "questions": list({item["field"]: item for item in questions or []}.values()),
    }


def _groups(branch_id, extra_group_ids=()):
    branch = _DATA["branches"][branch_id]
    group_ids = list(branch["group_ids"]) + list(extra_group_ids)
    return [_DATA["groups"][group_id] for group_id in group_ids]


def _pending_for_context(facts, reason_known):
    questions = []
    if _value(facts.get("scheme")) not in {"normal", "tatkaal"}:
        questions.append(_question("scheme"))
    if facts.get("age") is None:
        questions.append(_question("date_of_birth"))
    if not reason_known and not facts.get("reissue_reason"):
        questions.append(_question("reissue_reason"))
    return _result(
        "pending",
        gaps=["Confirm the reissue branch facts before showing a lost, stolen or damaged-passport checklist."],
        questions=questions,
    )


def _adult_age(facts):
    age = facts.get("age")
    if isinstance(age, bool):
        return None
    if isinstance(age, int):
        return age
    if isinstance(age, str) and re.fullmatch(r"\d+", age.strip()):
        return int(age.strip())
    return None


def _selected_branch(branch_id, facts, extra_gaps=None, extra_questions=None):
    branch = _DATA["branches"][branch_id]
    groups = _groups(branch_id)
    gaps = [*branch.get("gaps", []), *(extra_gaps or [])]
    questions = list(extra_questions or [])

    if branch_id == "damaged_recognizable":
        address_changed = _yes_no(facts.get("address_changed"))
        if address_changed == "yes":
            groups.append(_DATA["groups"]["present_address"])
        elif address_changed is None:
            questions.append(_question("address_changed"))
            gaps.append("For booklet row C, proof of present address is conditional on the address differing from the old passport.")

    if branch_id in {"lost_or_stolen", "damaged_beyond_recognition"}:
        copy_available = _yes_no(facts.get("old_passport_copy_available"))
        if copy_available == "yes":
            groups.append(_DATA["groups"]["prior_passport_copy"])
        elif copy_available is None:
            questions.append(_question("old_passport_copy_available"))
            gaps.append("Document 29 is listed only if the prior-passport copy is available; do not require it when it is unavailable.")

    particulars_changed = _yes_no(facts.get("particulars_changed"))
    if particulars_changed is None:
        questions.append(_question("particulars_changed"))
    elif particulars_changed == "yes":
        gaps.append("The applicant reports another particulars change. This edge covers only the lost/damaged-specific rows; check the relevant change-of-particulars row separately.")

    return _result(branch["scope"], groups, gaps, questions)


def _damage_result(facts, reason_kind):
    beyond = _yes_no(facts.get("passport_damaged_beyond_recognition"))
    flag_fields = ("passport_number_readable", "passport_name_legible", "passport_photo_intact")
    flags = {field: _yes_no(facts.get(field)) for field in flag_fields}
    known_no = any(value == "no" for value in flags.values())
    all_yes = all(value == "yes" for value in flags.values())
    missing_flags = [field for field, value in flags.items() if value is None]

    if reason_kind == "damaged_beyond_recognition":
        if beyond != "yes":
            questions = [_question("passport_damaged_beyond_recognition")]
            questions.extend(_question(field) for field in missing_flags)
            return _result(
                "pending",
                gaps=["The typed reissue reason does not establish whether Passport Seva classifies the damage under row D. Confirm that category before showing a damaged-passport checklist."],
                questions=questions,
            )
        if all_yes:
            return _result(
                "pending",
                gaps=["The reissue reason says ‘damaged beyond recognition’ while all three row C recognizability conditions are also confirmed. Resolve this conflict before showing either damage checklist."],
                questions=[_question("passport_damaged_beyond_recognition")],
            )
        return _selected_branch("damaged_beyond_recognition", facts)

    if beyond == "yes":
        if all_yes:
            return _result(
                "pending",
                gaps=["The applicant marks the passport as damaged beyond recognition while also confirming all three row C recognizability conditions. Resolve this conflict before showing either damage checklist."],
                questions=[_question("passport_damaged_beyond_recognition")],
            )
        return _selected_branch("damaged_beyond_recognition", facts)

    if all_yes:
        return _selected_branch("damaged_recognizable", facts)

    if known_no:
        if beyond == "no":
            return _result(
                "partial",
                gaps=["The available facts do not meet booklet row C’s three recognizability conditions, and the applicant says the passport is not damaged beyond recognition. The booklet does not specify this intermediate case; check with the Passport Seva office."],
            )
        return _result(
            "pending",
            gaps=["Row C requires all three recognizability conditions; row D applies to a passport damaged beyond recognition. The booklet does not define a more precise threshold."],
            questions=[_question("passport_damaged_beyond_recognition")],
        )

    questions = [_question(field) for field in missing_flags]
    return _result(
        "pending",
        gaps=["Row C applies only when the number is readable, the name legible and the photo intact. Confirm these facts before choosing a damaged-passport row."],
        questions=questions,
    )


def reissue_edge(facts: dict) -> dict | None:
    """Return verified Normal adult lost/stolen/damaged rows, or ``None``.

    The result is a narrow domestic Passport Seva extension, not an exhaustive
    reissue checklist. Call only for domestic cases; this module does not infer
    application location. ``groups`` contain normal rule dictionaries suitable
    for ``Knowledge._group``.
    Missing facts produce targeted ``questions`` and never select a damage row
    by assuming that one failed recognizability condition means “beyond
    recognition”.
    """
    if not isinstance(facts, dict):
        return None

    application_type = _value(facts.get("application_type"))
    if application_type != "reissue":
        return None

    reason_value = facts.get("reissue_reason")
    reason_kind = _reason(reason_value)
    scheme = _value(facts.get("scheme"))
    age = _adult_age(facts)

    if age is not None and age < 18:
        return None
    if reason_kind is None and reason_value:
        return None
    if scheme == "tatkaal":
        return None
    if scheme not in {"normal", "tatkaal"} or age is None or reason_kind is None:
        return _pending_for_context(facts, reason_known=reason_kind is not None)
    if scheme != "normal":
        return None

    if reason_kind == "lost_or_stolen":
        return _selected_branch("lost_or_stolen", facts)
    if reason_kind == "damaged_beyond_recognition":
        return _damage_result(facts, reason_kind)
    if reason_kind == "damaged":
        return _damage_result(facts, reason_kind)
    return None
