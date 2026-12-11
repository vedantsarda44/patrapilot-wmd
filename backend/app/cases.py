import re
import unicodedata
from datetime import date
from difflib import SequenceMatcher


INTAKE_TYPES = {"application", "receipt"}
COMPARISON_FIELDS = (
    "applicant_name", "date_of_birth", "father_name", "mother_name", "spouse_name",
    "present_address", "pin", "place_of_birth",
)
QUESTIONS = {
    "applicant_name": "What full name is on your application?",
    "date_of_birth": "What is your complete date of birth (YYYY-MM-DD)?",
    "application_type": "Are you applying for a fresh passport or a reissue?",
    "scheme": "Is your application Normal or Tatkaal?",
    "present_address": "What is the present address on your application?",
    "employment_type": "Are you a current government, PSU or statutory-body employee, a retired government official, or in another situation?",
    "citizenship_basis": "How did you acquire Indian citizenship? Choose birth, registration, naturalisation, or another basis.",
    "non_ecr": "Are you claiming Non-ECR status? Enter yes or no.",
    "non_ecr_basis": ("Which Non-ECR category are you claiming for yourself? PatraPilot can compare the listed evidence for education, age over 50, a qualifying diploma, a nursing qualification, a professional degree, a permanent immigration visa, more than three years abroad, or a seaman's Continuous Discharge Certificate (CDC). "
                       "This does not verify eligibility or recognition. Other routes, including tax, government-service, spouse/dependent and sea/deck-cadet cases, need the exact Passport Seva conditions. Choose the closest category or another basis."),
    "reissue_reason": "Why are you requesting reissue? For an expiry-only case enter expiry.",
    "expiry_over_three_years": "Did the previous passport expire more than three years ago? Enter yes or no.",
    "address_changed": "Is your present address different from the address in the old passport? Enter yes or no.",
    "particulars_changed": "Are you changing any particulars besides the present address? Enter yes or no.",
    "applicant_name_change": "Are you requesting any change to your own name in the application, including a spelling correction? Enter yes or no.",
    "fresh_name_change_type": "For a Fresh application, is this a surname change due to marriage, another requested name change, or are you unsure?",
    "reissue_name_change_type": "Which description best matches the applicant's Reissue name change: marriage, divorce or separation, remarriage, phonetic spelling discrepancy, major change, government/public-sector employee change, spouse-name addition, or unsure?",
    "relative_name_change_type": "On this Reissue, is the relative-name change about a father or mother's name, a spouse, or are you unsure?",
    "relative_name_change": "Are you requesting a change to your father’s, mother’s or spouse’s name on reissue? Enter yes or no.",
    "reissue_particular_change_type": "Besides any applicant/relative name change or current-address change, are you also changing another detail? Choose the category, no additional non-name change, or multiple/unsure. Confirm combined or unclear routes with Passport Seva.",
    "rpo_address_jurisdiction": "Is your present address inside the jurisdiction of the selected RPO? Enter inside or outside.",
    "minor_situation": "Which description best fits the minor's family or guardian situation?",
    "minor_adoption_route": "For this adopted minor, were the adoptive parents Indian or foreign? Choose the route stated in your adoption records; if you are unsure, choose unsure.",
    "minor_parental_consent": "Do both parents consent, has one parent not consented, or is consent not possible?",
    "minor_parent_passport_status": "Which description best matches the parents’ valid passports and spouse-name endorsement?",
    "minor_validity": "For a 15–17-year-old, which minor passport validity applies: regular minor validity or full validity for 10 years?",
    "passport_number_readable": "On the damaged passport, is the passport number readable?",
    "passport_name_legible": "On the damaged passport, is the name legible?",
    "passport_photo_intact": "On the damaged passport, is the photograph intact?",
    "passport_damaged_beyond_recognition": "Has the Passport Seva office classified the damaged passport as damaged beyond recognition? Choose unsure if this has not been determined.",
    "old_passport_copy_available": "Do you have the old passport's first two and last two pages, including its ECR/Non-ECR page?",
    "tatkaal_background_screen": (
        "The current Tatkaal list also excludes applicants repatriated from abroad at Government cost; "
        "deported to India or travelled on an Emergency Certificate; covered by Passports Act section "
        "6(2)(e) or (f); with an adverse police report or on a watch list; habitual passport losers; "
        "or who earlier travelled on forged or fake passports. Does any listed category apply? Choose "
        "no, yes, or unsure. You do not need to share details."
    ),
    "tatkaal_origin_screen": (
        "Does any origin category on the current Tatkaal list apply? It lists persons of Naga origin "
        "(including minors and persons of Naga origin living outside Nagaland) and persons of Jammu "
        "and Kashmir origin (including minors). Choose no, yes, or unsure."
    ),
    "tatkaal_fresh_category_screen": (
        "For this fresh application, does any listed special category apply: citizenship by registration "
        "or naturalisation; an adopted child; a child born through surrogacy; a child born out of wedlock "
        "with a single parent; or a minor with a single parent? Choose no, yes, or unsure."
    ),
    "tatkaal_reissue_change_screen": (
        "Does this reissue involve a change or correction of sex, appearance, signature, date of birth, "
        "or place of birth? Applicant-name and parent, mother, father, or spouse-name changes are asked "
        "separately. Choose no, yes, or unsure."
    ),
    "tatkaal_minor_annexure_c_screen": (
        "Will this minor application require Annexure C, the one-parent non-consent declaration? The "
        "current Tatkaal page lists a minor application with Annexure C as ineligible. Annexure C and "
        "the general Annexure D are different. Choose no, yes, or unsure."
    ),
}


def words(value: str):
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", value).casefold())


def canonical(field: str, value: str):
    if field in {"date_of_birth", "appointment_date"}:
        try:
            return date.fromisoformat(value.strip()).isoformat()
        except ValueError:
            return None
    return " ".join(words(value)) or None


def field_record(field: str, value: str, method: str):
    return {"value": value, "raw": value, "page": None, "method": method,
            "normalized": canonical(field, value)}


def effective_fields(document: dict):
    yield from ((field, record) for field, record in document["fields"].items()
                if field not in document.get("corrections", {}))
    for field, value in document.get("corrections", {}).items():
        if value is not None:
            yield field, field_record(field, value, "user_correction")


def supporting_fields(document: dict):
    records = dict(effective_fields(document))
    if "present_address" not in records and "document_address" in records:
        records["present_address"] = records["document_address"]
    if document["type"] not in {"spouse_passport", "parent_passport"} and "applicant_name" not in records and "holder_name" in records:
        records["applicant_name"] = records["holder_name"]
    return records


def reference(record: dict, document: dict | None = None):
    return {"value": record["value"], "raw": record.get("raw", record["value"]),
            "method": record.get("method"), "page": record.get("page"),
            "document_id": document["id"] if document else None,
            "document_type": document["type"] if document else None}


def build_profile(case: dict):
    candidates: dict[str, list] = {}
    for document in case["documents"]:
        if document["type"] not in INTAKE_TYPES:
            continue
        for field, record in effective_fields(document):
            if isinstance(record.get("value"), str) and canonical(field, record["value"]):
                candidates.setdefault(field, []).append(reference(record, document))

    profile = {}
    for field in candidates.keys() | case["confirmed"].keys():
        options = candidates.get(field, [])
        if field in case["confirmed"]:
            value = case["confirmed"][field]
            profile[field] = {"value": value, "status": "confirmed" if value is not None else "unknown",
                              "provenance": reference(field_record(field, value, "user_confirmed")) if value else None,
                              "candidates": options}
        elif len({canonical(field, item["value"]) for item in options}) == 1:
            preferred = next((item for item in options if item["document_type"] == "application"), options[0])
            profile[field] = {"value": preferred["value"], "status": "extracted",
                              "provenance": preferred, "candidates": options}
        else:
            profile[field] = {"value": None, "status": "conflicting", "provenance": None,
                              "candidates": options}
    return profile


def values(profile: dict):
    return {field: canonical(field, item["value"]) for field, item in profile.items()
            if item["value"] is not None}


def intake_questions(profile: dict, facts: dict, required: list[str]):
    questions = []
    for field in dict.fromkeys(required):
        if not facts.get(field):
            conflict = profile.get(field, {}).get("status") == "conflicting"
            prompt = QUESTIONS[field]
            if conflict:
                prompt = "Your intake documents show different values. " + prompt
            questions.append({"field": field, "question": prompt})
    return questions


def difference(field: str, left: str, right: str):
    first, second = canonical(field, left), canonical(field, right)
    if not first or not second or first == second:
        return None
    if field.endswith("_name"):
        if sorted(first.split()) == sorted(second.split()):
            return "name_order", "review"
        if any(len(token) == 1 for token in (first + " " + second).split()):
            return "name_initial", "review"
        if SequenceMatcher(None, first, second).ratio() >= 0.82:
            return "possible_spelling_difference", "review"
    if field in {"present_address", "pin"}:
        return "address_difference", "review"
    return "field_mismatch", "material"


def compare(profile: dict, documents: list[dict], address_types: set[str]):
    findings = []
    by_field: dict[str, list] = {field: [] for field in COMPARISON_FIELDS}
    for document in documents:
        if document["type"] in INTAKE_TYPES:
            continue
        for field, record in supporting_fields(document).items():
            if field not in by_field or not isinstance(record.get("value"), str):
                continue
            if document["type"] == "spouse_passport" and field not in {"spouse_name", "present_address", "pin"}:
                continue
            if field in {"present_address", "pin"} and document["type"] not in address_types | {"old_passport"}:
                continue
            if field in {"present_address", "pin"} and document["type"] == "old_passport":
                change = profile.get("address_changed", {}).get("value") or ""
                if canonical("address_changed", change) == "yes":
                    continue
            by_field[field].append(reference(record, document))

    for field, supporting in by_field.items():
        item = profile.get(field, {})
        baseline = item.get("provenance")
        if item.get("status") == "conflicting" and len(item["candidates"]) > 1:
            left = item["candidates"][0]
            right = next(candidate for candidate in item["candidates"][1:]
                         if canonical(field, candidate["value"]) != canonical(field, left["value"]))
            findings.append(finding(field, left, right, "intake_conflict", "review"))
        if baseline:
            pairs = [(baseline, candidate) for candidate in supporting]
        elif supporting:
            pairs = [(supporting[0], candidate) for candidate in supporting[1:]]
        else:
            pairs = []
        for left, right in pairs:
            result = difference(field, left["value"], right["value"])
            if result:
                findings.append(finding(field, left, right, *result))
    return findings


def finding(field: str, left: dict, right: dict, kind: str, severity: str):
    if kind == "intake_conflict":
        action = "Check both intake documents and confirm the value from the submitted application before relying on this assessment."
    elif kind == "address_difference":
        action = "Use applicable evidence for the present address on the application. Check the document’s full address and PIN. An older address on a different document may be expected."
    elif field == "date_of_birth":
        action = "Read both original records and confirm which date is correct. If an accepted alternative shows the correct complete date, assess that option first. If the submitted application is wrong, raise the exact error at the appointment."
    elif field.endswith("_name"):
        action = "Check the full name against the originals. Confirm whether this is formatting, a data error, or a legal change before pursuing a correction procedure."
    else:
        action = "Compare the exact values against the originals and confirm which record needs correction."
    return {"field": field, "kind": kind, "severity": severity, "left": left,
            "right": right, "next_step": action, "classification": "patrapilot_review"}
