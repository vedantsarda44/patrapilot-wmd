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
    if situation == values["adopted_situation"]:
        return _adoption_edge(facts, age, fields, values, sources)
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
            appointment = [{
                "text": (
                    "Passport Seva's Police Verification FAQ says children aged 15–18 who apply "
                    "for ten-year validity do so on a pre-PV basis. This does not settle the separate "
                    "official validity-wording conflict for a 15–17-year-old or establish this case's "
                    "complete document list. Confirm both with the current Document Advisor or the "
                    "jurisdictional Passport Office."
                ),
                "source_ids": ["GOV-16", "GOV-17", "GOV-23"],
            }]
            return _result([], gaps, [*sources, "GOV-16", "GOV-17"], questions, appointment)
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
    known_passport_statuses = {
        values["valid_parent_passport"],
        values["valid_parent_without_endorsement"],
        values["no_parent_passport"],
    }
    if passport_status not in known_passport_statuses:
        questions.append(passport_field)
        gaps.append(_DATA["gaps"]["passport_status"])
        return _result([], gaps, sources, questions)

    group_ids = ["parent_address", "annexure_d" if consent == values["both_consent"] else "annexure_c"]
    if passport_status == values["valid_parent_passport"]:
        group_ids.append("parent_passport_copy")
    elif passport_status == values["valid_parent_without_endorsement"]:
        group_ids.append("parent_passport_spouse_name")
    else:
        gaps.append(_DATA["gaps"]["post_pv"])
    gaps.append(_DATA["gaps"]["common_partial"])
    if consent == values["one_parent_not_consented"]:
        gaps.append(_DATA["gaps"]["one_parent_branch"])

    groups = [copy.deepcopy(_DATA["groups"][group_id]) for group_id in group_ids]
    appointment = []
    if consent == values["both_consent"]:
        appointment.append({
            "text": (
                "Passport Seva's minor special-cases page gives a separate attendance instruction: "
                "both parents, or one parent carrying both parents' passports, shall be present when "
                "a minor's fresh passport or reissue is issued. The page separately describes "
                "Annexure D as signed by both parents, so do not assume a pre-signed copy alone "
                "replaces the attendance instruction. If the "
                "PSK asks for a different arrangement in your case, ask which case-specific condition "
                "applies and confirm it with the PSK/RPO."
            ),
            "source_ids": ["GOV-22"],
        })
        if passport_status == values["valid_parent_passport"] and (age < 15 or facts.get(fields["validity"]) == values["short_validity"]):
            appointment.append({
                "text": "Passport Seva generally says police verification is not required for a minor passport limited to five years when either or both parents hold a valid passport, a parent’s name is mentioned in the spouse’s passport, and both parents’ Annexure D consent is available. The Passport Office makes the final decision on verification mode; treat this as a qualifying condition to check, not a guarantee.",
                "source_ids": ["GOV-23"],
            })
        elif passport_status == values["valid_parent_without_endorsement"]:
            appointment.append({
                "text": "The booklet says that when a parent has a valid passport but the spouse name is not endorsed, the parent should add the endorsement or furnish the marriage certificate. Confirm the exact document route and police-verification mode with the Passport Office.",
                "source_ids": ["GOV-02", "GOV-23"],
            })

    return _result(groups, gaps, sources, questions, appointment)


def _adoption_edge(facts: dict, age: int, fields: dict, values: dict, sources: list[str]) -> dict:
    adoption_field = fields["adoption_route"]
    adoption_route = facts.get(adoption_field)
    adoption_sources = list(dict.fromkeys([*sources, "GOV-03"]))
    questions = []
    gaps = []
    appointment = []

    if adoption_route in {None, "", values["unknown"]}:
        questions.append(adoption_field)
        gaps.append(_DATA["gaps"]["adoption_route"])
        return _result([], gaps, adoption_sources, questions)

    if adoption_route == values["foreign_adopters"]:
        gaps.append(_DATA["gaps"]["adoption_foreign_conflict"])
        appointment.append({
            "text": (
                "The selected GOV-03 foreign-parent adoption result showed present-address proof, "
                "DOB proof, court decree/order concerning the legal guardian (document 30), CARA "
                "NOC (document 21), and a copy of the guarantee executed before the Court concerned "
                "(document 22). GOV-02 Table 2 B.7 instead lists documents 1, 2, 20, 21, 22 and 24. "
                "The lists differ; neither omitted item is a waiver. Ask the jurisdictional Passport "
                "Office which route and evidence apply."
            ),
            "source_ids": ["GOV-02", "GOV-03"],
        })
        return _result([], gaps, adoption_sources, questions, appointment)

    if adoption_route != values["indian_adopters"]:
        questions.append(adoption_field)
        gaps.append(_DATA["gaps"]["adoption_route"])
        return _result([], gaps, adoption_sources, questions)

    consent_field = fields["consent"]
    consent = facts.get(consent_field)
    if consent in {None, "", values["unknown"]}:
        questions.append(consent_field)
        gaps.append(_DATA["gaps"]["confirm_inputs"])
        return _result([], gaps, adoption_sources, questions)
    if consent != values["both_consent"]:
        gaps.append(_DATA["gaps"]["adoption_consent"])
        appointment.append({
            "text": (
                "For a minor adopted by Indian parents, GOV-02 Table 2 B.6 lists Annexure C "
                "(one parent not given consent) or Annexure D (signed by both parents), according "
                "to the consent situation. The selected GOV-03 adoption result was checked with "
                "both-parent consent and showed Annexure D. PatraPilot has not verified the "
                "adoption-specific non-consent route; do not treat Annexure C as automatically "
                "sufficient for a different family situation."
            ),
            "source_ids": ["GOV-02", "GOV-03"],
        })
        return _result([], gaps, adoption_sources, questions, appointment)

    if age >= 15:
        validity_field = fields["validity"]
        validity = facts.get(validity_field)
        if validity in {None, "", values["unknown"]}:
            questions.append(validity_field)
            gaps.append(_DATA["gaps"]["confirm_inputs"])
            return _result([], gaps, adoption_sources, questions)
        if validity == values["full_validity"]:
            gaps.append(_DATA["gaps"]["full_validity"])
            appointment.append({
                "text": (
                    "Passport Seva's Police Verification FAQ says children aged 15–18 who apply for "
                    "ten-year validity do so on a pre-PV basis. This does not settle the separate "
                    "official validity-wording conflict or establish the adoption route's complete "
                    "document list. Confirm both with the current Document Advisor or the "
                    "jurisdictional Passport Office."
                ),
                "source_ids": ["GOV-16", "GOV-17", "GOV-23"],
            })
            return _result([], gaps, [*adoption_sources, "GOV-16", "GOV-17"], questions, appointment)
        if validity != values["short_validity"]:
            questions.append(validity_field)
            gaps.append(_DATA["gaps"]["confirm_inputs"])
            return _result([], gaps, adoption_sources, questions)

    group_ids = ["adoption_parent_address", "adoption_annexure_d", "adoption_evidence"]
    passport_status = facts.get(fields["parent_passport"])
    if passport_status == values["valid_parent_passport"]:
        group_ids.append("adoption_parent_passport")
    elif passport_status in {None, "", values["unknown"]}:
        questions.append(fields["parent_passport"])
        gaps.append(_DATA["gaps"]["adoption_passport_status"])
    elif passport_status == values["valid_parent_without_endorsement"]:
        appointment.append({
            "text": (
                "The booklet's Indian-adoption row lists parent-passport document 24 only if any "
                "with the spouse name endorsed. The checked parent-passport status says the "
                "endorsement is missing; this adoption branch does not prescribe an alternate. "
                "Confirm the applicable document with the Passport Office before relying on an "
                "unendorsed passport copy."
            ),
            "source_ids": ["GOV-02", "GOV-03"],
        })

    appointment.append({
        "text": (
            "Passport Seva's minor guidance separates the Annexure D signature from attendance: "
            "it says both parents, or either parent carrying both parents' passports, shall be "
            "present when a minor's fresh passport or reissue is issued. The published clause "
            "does not establish why a particular PSK asked for a parent to attend a specific "
            "appointment. Confirm that office's case-specific instruction with the PSK/RPO."
        ),
        "source_ids": ["GOV-22"],
    })
    appointment.append({
        "text": (
            "The booklet's Indian-adoption row B.6 lists parent-passport document 24 if any with "
            "the spouse name endorsed. Passport Seva's selected advisor note also says to carry "
            "parents' original passports and self-attested copies if they possess passports; that "
            "note is advice, not an unconditional mandatory row. This conditional passport item "
            "is separate from adopter-parent address proof and Annexure D and does not set the "
            "police-verification mode."
        ),
        "source_ids": ["GOV-02", "GOV-03"],
    })
    gaps.append(_DATA["gaps"]["adoption_partial"])
    groups = [copy.deepcopy(_DATA["groups"][group_id]) for group_id in group_ids]
    return _result(groups, gaps, adoption_sources, questions, appointment)


def _result(groups: list[dict], gaps: list[str], source_ids: list[str], questions: list[str],
            appointment: list[dict] | None = None) -> dict:
    return {
        "scope": "partial",
        "groups": groups,
        "gaps": list(dict.fromkeys(gaps)),
        "source_ids": list(dict.fromkeys(source_ids)),
        "questions": list(dict.fromkeys(questions)),
        "appointment": appointment or [],
    }
