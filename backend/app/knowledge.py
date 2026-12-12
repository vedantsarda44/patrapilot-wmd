import json
import re
from datetime import date
from pathlib import Path

from .cases import QUESTIONS, build_profile, canonical, compare, intake_questions, supporting_fields, values
from .minor_edges import minor_edge
from .name_change_edges import name_change_guidance
from .reissue_edges import reissue_edge
from .reissue_particular_edges import reissue_particular_guidance


BASE_FIELDS = ["applicant_name", "date_of_birth", "application_type", "scheme", "present_address"]
EXPIRY_REASONS = {"expiry", "expired", "due to expire", "validity expired within 3 years due to expire",
                  "validity expired within 3 years", "validity expired more than 3 years ago"}
REISSUE_REASON_ALIASES = {
    "lost passport": "lost", "passport lost": "lost", "stolen passport": "stolen", "passport stolen": "stolen",
    "reissue of short validity passport": "short validity", "short validity passport": "short validity",
    "exhaustion of visa pages": "exhausted pages", "exhaustion of pages": "exhausted pages",
    "passport damaged beyond recognition": "damaged beyond recognition",
}
NON_ECR_BASIS_ALIASES = {
    "education": "education",
    "matriculation": "education",
    "matriculation or higher": "education",
    "educational qualification": "education",
    "matriculation or higher qualification": "education",
    "age over 50": "age_over_50",
    "over 50": "age_over_50",
    "above 50": "age_over_50",
    "above age 50": "age_over_50",
    "age above 50": "age_over_50",
    "age over 50 years": "age_over_50",
    "age above 50 years": "age_over_50",
    "age greater than 50": "age_over_50",
    "over the age of 50": "age_over_50",
    "above the age of 50": "age_over_50",
    "age 51 or above": "age_over_50",
    "diploma": "diploma",
    "vocational diploma": "diploma",
    "polytechnic diploma": "diploma",
    "ncvt/scvt diploma": "diploma",
    "nursing": "nursing",
    "nursing qualification": "nursing",
    "professional degree": "professional_degree",
    "professional degree holder": "professional_degree",
    "permanent immigration visa": "permanent_immigration_visa",
    "immigration visa": "permanent_immigration_visa",
    "permanent resident card": "permanent_immigration_visa",
    "overseas stay": "overseas_stay_over_three_years",
    "overseas stay over three years": "overseas_stay_over_three_years",
    "more than three years abroad": "overseas_stay_over_three_years",
    "more than 1095 days abroad": "overseas_stay_over_three_years",
    "seaman cdc": "seaman_cdc",
    "seaman with cdc": "seaman_cdc",
    "seafarer with cdc": "seaman_cdc",
    "continuous discharge certificate": "seaman_cdc",
}
NON_ECR_SUPPORTED_BASES = {
    "education", "age_over_50", "diploma", "nursing", "professional_degree",
    "permanent_immigration_visa", "overseas_stay_over_three_years", "seaman_cdc",
}


def applies(facts: dict, conditions: dict):
    """False wins over unknown when a rule has several preconditions."""
    unresolved = False
    for field, expected in conditions.items():
        actual = facts.get(field)
        if actual is None:
            unresolved = True
        elif isinstance(expected, dict):
            if ("in" in expected and actual not in expected["in"] or
                    "lt" in expected and actual >= expected["lt"] or
                    "gte" in expected and actual < expected["gte"]):
                return False
        elif actual != expected:
            return False
    return None if unresolved else True


def age_on(born: date, day: date):
    return day.year - born.year - ((day.month, day.day) < (born.month, born.day))


def rule_match(facts: dict, rule: dict):
    if "when_any" not in rule:
        return applies(facts, rule["when"])
    results = [applies(facts, conditions) for conditions in rule["when_any"]]
    return True if True in results else None if None in results else False


class Knowledge:
    def __init__(self, directory: Path):
        self.directory = directory
        self.catalog = self._read("requirements.json", {"version": "none", "groups": [], "appointment": []})
        self.sources = {source["id"]: source for source in self._read("sources.json", [])}
        self.guidance = self._read("founder_guidance.json", [])
        self.tatkaal = self._read("tatkaal.json", None)
        self.objections = self._read("objections.json", {})
        self.address_types = {item["type"] for rule in self.catalog["groups"]
                              if rule["purpose"] == "present_address" for item in rule["options"]}

    def _read(self, filename: str, default):
        path = self.directory / filename
        return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else default

    def citations(self, ids: list[str]):
        citations = []
        for source_id in ids:
            source = self.sources.get(source_id)
            if source and source.get("verification") == "verified":
                citations.append({key: source[key] for key in ("id", "title", "url", "locator")})
        return citations

    def _grounded(self, record: dict):
        links = self.citations(record["source_ids"])
        return len(links) == len(record["source_ids"]) > 0

    def _case_objections(self, documents: list[dict]):
        """Return only an objection code and bounded official guidance, never notice text."""
        codes = {item["code"]: item for item in self.objections.get("codes", [])}
        records = []
        for document in documents:
            if document.get("type") != "objection_notice":
                continue
            extracted = document.get("fields", {}).get("objection_code", {})
            corrections = document.get("corrections", {})
            corrected = "objection_code" in corrections
            raw_code = corrections.get("objection_code") if corrected else extracted.get("value")
            ambiguous = bool(extracted.get("ambiguous")) and not corrected
            if ambiguous:
                raw_code = None
            match = re.fullmatch(r"\s*OBJ\s*[-:#]?\s*(\d{2})\s*", raw_code, re.IGNORECASE) if isinstance(raw_code, str) else None
            code = f"OBJ{match.group(1)}" if match else None
            source_ids = ["GOV-25"]
            if code in codes:
                item = codes[code]
                source_ids = list(item["source_ids"])
                text = f"{item['action']} {item['limits']}"
                status = "mapped"
            elif code:
                unknown = self.objections.get("unknown_code_action", {})
                source_ids = list(unknown.get("source_ids", ["GOV-25"]))
                text = unknown.get("text", "This code is outside the limited official entries currently verified.")
                status = "unknown_code"
            else:
                text = ("I couldn't read one clear objection code. Check the notice itself, then correct the "
                        "code here if it is visible. Share only the code in chat; remove names and file numbers.")
                status = "ambiguous" if ambiguous else "code_not_found"
            records.append({
                "document_id": document.get("id"), "code": code, "status": status,
                "text": text, "source_ids": source_ids, "sources": self.citations(source_ids),
            })
        return records

    def report(self, case: dict, today: date, *, include_recommendations: bool = False):
        profile = build_profile(case)
        facts = values(profile)
        basis = facts.get("non_ecr_basis")
        if isinstance(basis, str):
            normalized_basis = " ".join(basis.strip().casefold().replace("_", " ").split())
            facts["non_ecr_basis"] = NON_ECR_BASIS_ALIASES.get(normalized_basis, basis)
        if facts.get("application_type") not in {"fresh", "reissue"}:
            facts.pop("application_type", None)
        if facts.get("scheme") not in {"normal", "tatkaal"}:
            facts.pop("scheme", None)
        for field in ("non_ecr", "address_changed", "particulars_changed", "expiry_over_three_years"):
            if facts.get(field) not in {"yes", "no"}:
                facts.pop(field, None)
        for field in ("applicant_name_change", "relative_name_change", "tatkaal_background_screen",
                      "tatkaal_origin_screen", "tatkaal_fresh_category_screen",
                      "tatkaal_reissue_change_screen", "tatkaal_minor_annexure_c_screen"):
            if facts.get(field) not in {"yes", "no", "unsure"}:
                facts.pop(field, None)
        allowed_name_change_types = {
            "fresh_name_change_type": {"marriage surname", "other change", "unsure"},
            "reissue_name_change_type": {"marriage", "divorce or separation", "remarriage",
                                         "phonetic discrepancy", "major change", "government employee",
                                         "spouse name addition", "unsure"},
            "relative_name_change_type": {"father or mother", "spouse", "unsure"},
        }
        for field, choices in allowed_name_change_types.items():
            if facts.get(field) not in choices:
                facts.pop(field, None)
        allowed_reissue_particular_change_types = {
            "sex", "appearance", "date of birth", "place of birth",
            "signature", "ecr deletion", "multiple or unsure", "no additional change",
        }
        if facts.get("reissue_particular_change_type") not in allowed_reissue_particular_change_types:
            facts.pop("reissue_particular_change_type", None)
        if facts.get("employment_type") not in {"government", "retired government", "other"}:
            facts.pop("employment_type", None)
        if facts.get("citizenship_basis") == "naturalization":
            facts["citizenship_basis"] = "naturalisation"
        if facts.get("citizenship_basis") not in {"birth", "registration", "naturalisation", "other"}:
            facts.pop("citizenship_basis", None)
        if facts.get("rpo_address_jurisdiction") not in {"inside", "outside", "unsure"}:
            facts.pop("rpo_address_jurisdiction", None)
        reason = facts.get("reissue_reason")
        if reason in REISSUE_REASON_ALIASES:
            facts["reissue_reason"] = REISSUE_REASON_ALIASES[reason]
        if "expiry_over_three_years" not in facts:
            exact_expiry = facts.get("reissue_reason")
            if exact_expiry in {"due to expire", "validity expired within 3 years", "validity expired within 3 years due to expire"}:
                facts["expiry_over_three_years"] = "no"
            elif exact_expiry == "validity expired more than 3 years ago":
                facts["expiry_over_three_years"] = "yes"
        raw_dob = facts.get("date_of_birth")
        born = date.fromisoformat(raw_dob) if raw_dob else None
        if born and born > today:
            facts.pop("date_of_birth", None)
            born = None
        if born:
            facts["age"] = age_on(born, today)
        scope, required, gaps = self._scope(facts)
        if (facts.get("non_ecr") == "yes" and facts.get("non_ecr_basis") == "age_over_50"
                and facts.get("age", 0) <= 50):
            gaps.append("The selected Non-ECR age category is for people above 50. At age 50 or below, confirm another qualifying category and its evidence on Passport Seva’s full list.")
        minor_result = minor_edge(facts)
        reissue_result = reissue_edge(facts) if facts.get("application_type") == "reissue" else None
        edge_results = [result for result in (minor_result, reissue_result) if result is not None]

        if minor_result is not None:
            scope = minor_result["scope"]
            gaps = list(minor_result["gaps"])
            required = list(BASE_FIELDS)
        if reissue_result is not None:
            scope = reissue_result["scope"]
            gaps = list(reissue_result["gaps"])
            required = list(BASE_FIELDS)
            required.append("reissue_reason")

        if facts.get("application_type") == "fresh":
            if "applicant_name_change" not in required:
                required.append("applicant_name_change")
            if facts.get("applicant_name_change") == "yes" and facts.get("age", 0) >= 18 and facts.get("scheme") == "normal":
                required.append("fresh_name_change_type")
            if facts.get("applicant_name_change") in {None, "unsure"} and facts.get("age") is not None:
                gaps.append("Confirm whether the name requested on the Fresh application differs from the applicant's current records. If it does, the regular Fresh checklist alone may not cover name-change evidence.")
                if scope == "baseline":
                    scope = "partial"
        elif facts.get("application_type") == "reissue" and facts.get("particulars_changed") == "yes":
            for field in ("applicant_name_change", "relative_name_change"):
                if field not in required:
                    required.append(field)
            if facts.get("applicant_name_change") == "yes":
                required.append("reissue_name_change_type")
            if facts.get("relative_name_change") == "yes":
                required.append("relative_name_change_type")
            required.append("reissue_particular_change_type")

        reissue_address_advisor_conflict = (
            facts.get("application_type") == "reissue"
            and facts.get("scheme") == "normal"
            and facts.get("age", 0) >= 18
            and facts.get("employment_type") == "other"
            and facts.get("reissue_reason") == "due to expire"
            and facts.get("expiry_over_three_years") == "no"
            and facts.get("address_changed") == "no"
        )
        if reissue_address_advisor_conflict:
            scope = "partial"
            gaps.append(
                "Source conflict for this tested profile: the current Passport Seva Re-issue Advisor marks "
                "present-address proof mandatory for Normal / Adult / Others / Validity Due to Expire even "
                "when the passport address is unchanged, while booklet Table 2 row B.1 conditions that proof "
                "on an address change. PatraPilot cannot resolve this discrepancy or treat the booklet row as "
                "an official waiver; confirm with the jurisdictional Passport Office. Optional precaution: "
                "if you already have it, you may carry suitable present-address proof; PatraPilot is not "
                "marking it mandatory."
            )

        name_guidance = name_change_guidance(facts)
        if name_guidance:
            if all(self._grounded(item) for item in name_guidance):
                for item in name_guidance:
                    item["sources"] = self.citations(item["source_ids"])
                if scope == "baseline":
                    scope = "partial"
                gaps.append("The uploaded name-change evidence is not automatically validated against the official name-change row. Check the row-specific records and confirm any unclear name link with the Passport Office.")
            else:
                name_guidance = []
                gaps.append("Source verification is incomplete for the applicable name-change route.")

        reissue_particular_guidance_items = reissue_particular_guidance(facts)
        if reissue_particular_guidance_items:
            if all(self._grounded(item) for item in reissue_particular_guidance_items):
                for item in reissue_particular_guidance_items:
                    item["sources"] = self.citations(item["source_ids"])
            else:
                reissue_particular_guidance_items = []
                gaps.append("Source verification is incomplete for the applicable Reissue particulars row.")

        groups = []
        for rule in self.catalog["groups"]:
            # A selected lost/damaged row is intentionally isolated from the
            # generic adult reissue row, which otherwise assumes an old passport.
            if reissue_result is not None and reissue_result["scope"] == "partial":
                break
            match = rule_match(facts, rule)
            if scope in {"out_of_scope", "pending"} or match is False:
                continue
            if facts.get("scheme") == "tatkaal":
                rule = dict(rule, source_ids=list(dict.fromkeys(rule["source_ids"] + ["GOV-05"])))
            if not self._grounded(rule):
                gaps.append(f"Source verification is incomplete for {rule['label'].lower()}.")
                continue
            if not rule.get("effective_from") or today.isoformat() >= rule["effective_from"]:
                groups.append(self._group(rule, case, facts, match))

        for edge_result in edge_results:
            for field in edge_result["questions"]:
                field_name = field if isinstance(field, str) else field.get("field")
                if field_name and field_name not in required:
                    required.append(field_name)
            for rule in edge_result["groups"]:
                if not self._grounded(rule):
                    gaps.append(f"Source verification is incomplete for {rule['label'].lower()}.")
                    continue
                groups.append(self._group(rule, case, facts, True))

        eligibility = []
        tatkaal_notice_sources = []
        help_ids = ["GOV-04" if facts.get("application_type") == "reissue" else "GOV-03"]
        for edge_result in edge_results:
            help_ids.extend(edge_result["source_ids"])
        if facts.get("scheme") == "tatkaal":
            help_ids.insert(0, "GOV-05")
            self._tatkaal(case, facts, groups, eligibility, gaps, help_ids, tatkaal_notice_sources)
            if eligibility:
                groups.clear()
        if facts.get("non_ecr") == "yes":
            help_ids.append("GOV-09")
        if facts.get("application_type") == "reissue" and gaps:
            help_ids.append("GOV-02")
            if facts.get("employment_type") == "government":
                help_ids.extend(["GOV-11", "GOV-10"])
        if reissue_address_advisor_conflict:
            help_ids.extend(["GOV-02", "GOV-24"])
        for item in name_guidance:
            help_ids.extend(item["source_ids"])
        for item in reissue_particular_guidance_items:
            help_ids.extend(item["source_ids"])

        questions = intake_questions(profile, facts, required)
        positions = {item["field"]: index for index, item in enumerate(questions)}
        for edge_result in edge_results:
            for item in edge_result["questions"]:
                if isinstance(item, str):
                    field, question = item, QUESTIONS.get(item, item.replace("_", " ").capitalize())
                else:
                    field, question = item.get("field"), item.get("question")
                if not field or not question:
                    continue
                if profile.get(field, {}).get("status") == "conflicting":
                    question = "Your intake documents show different values. " + question
                row = {"field": field, "question": question}
                if field in positions:
                    questions[positions[field]] = row
                else:
                    positions[field] = len(questions)
                    questions.append(row)
        findings = compare(profile, case["documents"], self.address_types)
        appointment_date = facts.get("appointment_date")
        days = (date.fromisoformat(appointment_date) - today).days if appointment_date else None
        appointment = [dict(item, sources=self.citations(item["source_ids"]))
                       for item in self.catalog["appointment"] if self._grounded(item)]
        for edge_result in edge_results:
            appointment.extend(
                dict(item, sources=self.citations(item["source_ids"]))
                for item in edge_result.get("appointment", []) if self._grounded(item)
            )
        gap_source_ids = list(tatkaal_notice_sources)
        if reissue_address_advisor_conflict:
            gap_source_ids.extend(["GOV-02", "GOV-24"])
        for item in name_guidance:
            gap_source_ids.extend(item["source_ids"])
        for item in reissue_particular_guidance_items:
            gap_source_ids.extend(item["source_ids"])
        return {"knowledge_version": self.catalog["version"], "scope": scope,
                "profile": profile, "questions": questions, "requirements": groups, "eligibility": eligibility,
                "findings": findings, "appointment": appointment, "days_to_appointment": days,
                "official_help": self.citations(list(dict.fromkeys(help_ids))),
                "coverage_gaps": list(dict.fromkeys(gaps)),
                "coverage_gap_source_ids": list(dict.fromkeys(gap_source_ids)),
                "name_change_guidance": name_guidance,
                "reissue_particular_guidance": reissue_particular_guidance_items,
                "case_objections": self._case_objections(case.get("documents", [])),
                "objection_reference": self.objections,
                "recommendations": self.applicable_guidance(facts, findings, groups) if include_recommendations else [],
                "disclosure": "PatraPilot is an independent preparation tool. Passport authorities decide document acceptance and issuance."}

    def _scope(self, facts: dict):
        gaps = []
        required = BASE_FIELDS.copy()
        eligibility_facts = [facts.get(field) for field in ("application_type", "scheme", "age")]
        if None in eligibility_facts:
            return "pending", required, ["Confirm application type, scheme and date of birth to identify the relevant checklist."]
        if facts.get("scheme") == "tatkaal":
            if facts["application_type"] not in {"fresh", "reissue"}:
                return "pending", required, ["Confirm whether this is a fresh issue or reissue before checking Tatkaal conditions."]
            required.extend(["applicant_name_change", "rpo_address_jurisdiction"])
            required.extend(self.tatkaal["screening"]["common_fields"])
            if facts.get("application_type") == "reissue":
                required.extend(["reissue_reason", "relative_name_change", *self.tatkaal["screening"]["reissue_fields"]])
                if facts.get("age", 18) < 18:
                    required.extend(self.tatkaal["screening"]["minor_fields"])
                if facts.get("reissue_reason") in {"damaged", "damaged passport", "passport damaged"}:
                    required.append("passport_damaged_beyond_recognition")
            else:
                required.extend(self.tatkaal["screening"]["fresh_fields"])
                if facts["age"] < 18:
                    required.extend(self.tatkaal["screening"]["minor_fields"])
            if facts["application_type"] == "fresh" and facts["age"] >= 18:
                required.extend(["citizenship_basis", "non_ecr"])
                if facts.get("non_ecr") == "yes":
                    required.append("non_ecr_basis")
            return "partial", required, ["This guidance uses the GOV-05 Passport Seva Tatkaal page snapshot retrieved on 5 December 2026; it does not check the live page. The 12 December spot-check returned no usable GOV-05 page text. These self-reported answers do not establish eligibility. Confirm current exclusions, unresolved conflicts and remaining documents with Passport Seva."]
        if facts["age"] < 18:
            scope = "partial" if facts["application_type"] == "fresh" else "out_of_scope"
            return scope, required, ["Minor cases use a separate, conditional checklist. Use the official Document Advisor for special family circumstances, police-verification requirements and any branch not covered here."]
        required.append("employment_type")
        if facts["application_type"] == "reissue":
            required.extend(["reissue_reason", "address_changed", "particulars_changed"])
            reason = facts.get("reissue_reason")
            if reason in EXPIRY_REASONS:
                required.append("expiry_over_three_years")
            if (reason and reason not in EXPIRY_REASONS | {"short validity", "exhausted pages"}) or facts.get("particulars_changed") == "yes":
                return "out_of_scope", required, ["This checklist covers expiry, short-validity renewal and exhausted pages with no changes besides a possible address change. Use the official Document Advisor for other reasons."]
            if not reason or not facts.get("particulars_changed") or reason in EXPIRY_REASONS and not facts.get("expiry_over_three_years"):
                return "pending", required, ["Confirm why you are reissuing, how long ago the passport expired, and whether particulars changed."]
            if reason in EXPIRY_REASONS and facts.get("expiry_over_three_years") == "yes":
                gaps.append("For expiry more than three years ago, the official reissue matrix lists additional document group 41 only if post-police verification is required. Use the official booklet and advisor to check that branch.")
            if facts.get("employment_type") == "government":
                gaps.append("The Passport Seva FAQ lists A, G or H as alternatives for employees. The reissue booklet’s employee row lists G and H together. Confirm the applicable submission with the official advisor or passport office.")
        else:
            required.extend(["non_ecr", "citizenship_basis"])
            if facts.get("citizenship_basis") not in {None, "birth"}:
                return "out_of_scope", required, ["This checklist covers the citizenship-by-birth branch. Use the official advisor for other citizenship categories and their evidence."]
            if not facts.get("citizenship_basis"):
                gaps.append("Confirm how you acquired Indian citizenship to identify the correct application branch.")
            if facts.get("employment_type") == "retired government":
                gaps.append("The fresh retired-government-official branch can include pension evidence where post-police verification is required. Check that route in the official Document Advisor.")
            if facts.get("non_ecr") == "yes":
                required.append("non_ecr_basis")
                if facts.get("non_ecr_basis") not in NON_ECR_SUPPORTED_BASES:
                    gaps.append("Non-ECR evidence depends on the qualifying category. See Passport Seva’s Non-ECR list to establish the applicable evidence.")
        return "partial" if gaps else "baseline", required, gaps

    def _tatkaal(self, case, facts, groups, eligibility, gaps, help_ids, notice_source_ids):
        if not self.tatkaal or not self._grounded(self.tatkaal):
            gaps.append("Source verification is incomplete for the Tatkaal document list.")
            return
        if facts.get("application_type") == "reissue" and facts.get("particulars_changed") == "yes":
            route = facts.get("reissue_particular_change_type")
            if route in {None, "multiple or unsure"} or (
                route == "no additional change"
                and facts.get("applicant_name_change") == "no"
                and facts.get("relative_name_change") == "no"
            ):
                return
            tatkaal_change_rows = {
                "sex": ("E.7", True), "appearance": ("E.8", False),
                "date of birth": ("E.9", False), "place of birth": ("E.10", False),
                "signature": ("E.12", True),
            }
            if route in tatkaal_change_rows:
                row, explicit_exclusion = tatkaal_change_rows[route]
                if explicit_exclusion:
                    text = (f"Selected booklet row {row} explicitly says this change cannot be applied for under "
                            "Tatkaal. PatraPilot is withholding the additional-document count; confirm the Normal "
                            "route and current process with Passport Seva.")
                    status = "published_exclusion_matches_confirmed_fact"
                else:
                    text = (f"Selected booklet row {row} has no Tatkaal document list printed. A blank cell does not "
                            "establish eligibility, and Passport Seva's current Tatkaal screen lists this change for "
                            "review. PatraPilot is withholding the additional-document count until the route is "
                            "confirmed with Passport Seva.")
                    status = "official_confirmation_required"
                source_ids = ["GOV-02", "GOV-05"]
                eligibility.append({"status": status, "text": text, "source_ids": source_ids,
                                    "sources": self.citations(source_ids)})
                return
        source_ids = self.tatkaal["source_ids"]
        for check in self.tatkaal["checks"]:
            if applies(facts, check["when"]) is True:
                check_source_ids = check.get("source_ids", source_ids)
                eligibility.append({"status": check.get("status", "published_exclusion_matches_confirmed_fact"), "text": check["text"],
                                    "source_ids": check_source_ids, "sources": self.citations(check_source_ids)})
        if eligibility:
            return
        if "age" not in facts or "application_type" not in facts:
            return

        screening_fields = [*self.tatkaal["screening"]["common_fields"]]
        if facts["application_type"] == "fresh":
            screening_fields.extend(self.tatkaal["screening"]["fresh_fields"])
        else:
            screening_fields.extend(self.tatkaal["screening"]["reissue_fields"])
        if facts["age"] < 18:
            screening_fields.extend(self.tatkaal["screening"]["minor_fields"])

        route_fields = ["applicant_name_change", "rpo_address_jurisdiction"]
        if facts["application_type"] == "reissue":
            route_fields.append("relative_name_change")
        uncertain = [field for field in [*route_fields, *screening_fields]
                     if facts.get(field) == "unsure"]
        if uncertain:
            eligibility.append({
                "status": "official_confirmation_required",
                "text": "One or more Tatkaal exclusion-screen answers are unsure. PatraPilot is leaving the additional-document count hidden until the relevant category is confirmed with Passport Seva.",
                "source_ids": ["GOV-05"], "sources": self.citations(["GOV-05"]),
            })
            return

        # The additional Tatkaal document count is shown only when the exclusion
        # screen is complete and clear. Missing answers remain visible as intake
        # questions; they are not treated as a negative answer.
        if any(facts.get(field) != "no" for field in screening_fields):
            return
        if any(facts.get(field) is None for field in route_fields):
            return
        if facts.get("applicant_name_change") != "no" or facts.get("rpo_address_jurisdiction") != "inside":
            return
        if facts["application_type"] == "fresh":
            if facts.get("citizenship_basis") in {"registration", "naturalisation"}:
                return
            if facts["age"] >= 18 and facts.get("citizenship_basis") is None:
                return
            if facts["age"] >= 18 and facts.get("citizenship_basis") != "birth":
                eligibility.append({
                    "status": "official_confirmation_required",
                    "text": "This fresh-application citizenship branch is outside PatraPilot’s verified Tatkaal screen. Confirm the route with Passport Seva before relying on a Tatkaal checklist.",
                    "source_ids": ["GOV-05"], "sources": self.citations(["GOV-05"]),
                })
                return
            if facts["age"] >= 18 and facts.get("non_ecr") not in {"yes", "no"}:
                return
            if facts["age"] >= 18 and facts.get("non_ecr") == "yes" and not facts.get("non_ecr_basis"):
                return
        else:
            reason = facts.get("reissue_reason")
            if not reason:
                return
            if facts.get("relative_name_change") != "no":
                return
            if facts.get("tatkaal_reissue_change_screen") != "no":
                return
            if reason not in (EXPIRY_REASONS | {"lost", "stolen", "short validity", "exhausted pages", "damaged", "damaged beyond recognition"}):
                eligibility.append({
                    "status": "official_confirmation_required",
                    "text": "This reissue reason is outside PatraPilot’s verified Tatkaal screen. Confirm the route and supporting documents with Passport Seva before relying on a Tatkaal checklist.",
                    "source_ids": ["GOV-05"], "sources": self.citations(["GOV-05"]),
                })
                return
            if reason in {"damaged", "damaged passport", "passport damaged"}:
                damage = facts.get("passport_damaged_beyond_recognition")
                if damage == "unsure" or damage not in {"yes", "no"}:
                    if damage == "unsure":
                        eligibility.append({
                            "status": "official_confirmation_required",
                            "text": "The damaged-passport category is not confirmed. Passport Seva excludes damage beyond recognition from Tatkaal; confirm the classification before relying on a checklist.",
                            "source_ids": ["GOV-05"], "sources": self.citations(["GOV-05"]),
                        })
                    return
                if damage == "yes":
                    eligibility.append({
                        "status": "published_exclusion_matches_confirmed_fact",
                        "text": "The current Passport Seva Tatkaal list excludes reissue where the passport is damaged beyond recognition.",
                        "source_ids": ["GOV-05"], "sources": self.citations(["GOV-05"]),
                    })
                    return

        minor = facts["age"] < 18
        options = []
        for option in self.tatkaal["options"]:
            if minor and option["number"] > 6:
                continue
            if option.get("only_application_type", facts["application_type"]) != facts["application_type"]:
                continue
            options.append(dict(option, match_fields=["applicant_name"], manual_review=True))
        rule = {"id": "tatkaal-additional-documents", "purpose": "tatkaal_additional_documents",
                "label": "Additional Tatkaal documents", "operator": "at_least", "minimum": 2 if minor else 3,
                "source_ids": source_ids, "options": options, "note": self.tatkaal["qualification_note"]}
        groups.append(self._group(rule, case, facts, True))
        if facts["age"] == 18:
            age_sources = ["GOV-05", "GOV-18", "GOV-19", "GOV-20"]
            help_ids.extend(age_sources)
            notice_source_ids.extend(age_sources)
            gaps.append(
                "You are exactly 18. The statutory Tatkaal rule and Passport Manual put applicants aged "
                "18 and above in the adult count group, so this checklist shows three additional documents. "
                "The current Passport Seva page and undertaking say over 18 and below 18, leaving age 18 "
                "unstated there. Confirm the operational treatment with the Passport Office before relying "
                "on Tatkaal. Other applicable documents are separate."
            )

    def _group(self, rule: dict, case: dict, facts: dict, match: bool | None):
        options = []
        for item in rule["options"]:
            records = []
            for doc in case["documents"]:
                if doc["type"] != item["type"]:
                    continue
                fields = supporting_fields(doc)
                compatible = item.get("manual_review") is not True
                for field in item.get("match_fields", []):
                    value = fields.get(field, {}).get("value")
                    if not value or not facts.get(field) or canonical(field, value) != facts[field]:
                        compatible = False
                expected_pin = facts.get("pin")
                document_pin = fields.get("pin", {}).get("value")
                if rule["purpose"] == "present_address" and expected_pin and document_pin:
                    compatible = compatible and expected_pin == canonical("pin", document_pin)
                document_dob = fields.get("date_of_birth", {}).get("value")
                expected_dob = facts.get("date_of_birth")
                if doc["type"] != "spouse_passport" and document_dob and expected_dob:
                    compatible = compatible and expected_dob == canonical("date_of_birth", document_dob)
                records.append({"document_id": doc["id"],
                                "status": "candidate" if compatible and doc["status"] in {"complete", "partial"} else "needs_review"})
            options.append(dict(item, uploads=records))
        minimum = len(options) if rule["operator"] == "all" else rule.get("minimum", 1)
        present = sum(any(doc["status"] == "candidate" for doc in item["uploads"]) for item in options)
        if match is None:
            status = "conditional"
        elif present >= minimum:
            status = "candidate_documents_found"
        elif any(item["uploads"] for item in options):
            status = "review_uploads"
        else:
            status = "no_matching_upload"
        return dict(rule, options=options, status=status, minimum=minimum,
                    sources=self.citations(rule["source_ids"]))

    def applicable_guidance(self, facts, findings, groups):
        guidance_facts = dict(facts)
        guidance_facts.update({f"{finding['field']}_difference": True for finding in findings})
        active_groups = {group["id"] for group in groups if group["status"] != "conditional"}
        return [
            {key: entry[key] for key in ("id", "title", "recommendation", "topic")}
            | {"classification": "patrapilot_recommendation"}
            for entry in self.guidance
            if entry.get("approved") is True and rule_match(guidance_facts, entry) is True
            and set(entry.get("requires_groups", [])) <= active_groups
        ]
