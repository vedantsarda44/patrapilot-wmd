import json
from datetime import date
from pathlib import Path

from .cases import QUESTIONS, build_profile, canonical, compare, intake_questions, supporting_fields, values
from .minor_edges import minor_edge
from .reissue_edges import reissue_edge


BASE_FIELDS = ["applicant_name", "date_of_birth", "application_type", "scheme", "present_address"]
EXPIRY_REASONS = {"expiry", "expired", "due to expire", "validity expired within 3 years due to expire",
                  "validity expired within 3 years", "validity expired more than 3 years ago"}
REISSUE_REASON_ALIASES = {
    "lost passport": "lost", "passport lost": "lost", "stolen passport": "stolen", "passport stolen": "stolen",
    "reissue of short validity passport": "short validity", "short validity passport": "short validity",
    "exhaustion of visa pages": "exhausted pages", "exhaustion of pages": "exhausted pages",
    "passport damaged beyond recognition": "damaged beyond recognition",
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

    def report(self, case: dict, today: date, *, include_recommendations: bool = False):
        profile = build_profile(case)
        facts = values(profile)
        if facts.get("application_type") not in {"fresh", "reissue"}:
            facts.pop("application_type", None)
        if facts.get("scheme") not in {"normal", "tatkaal"}:
            facts.pop("scheme", None)
        for field in ("non_ecr", "address_changed", "particulars_changed", "applicant_name_change",
                      "relative_name_change", "expiry_over_three_years"):
            if facts.get(field) not in {"yes", "no"}:
                facts.pop(field, None)
        if facts.get("employment_type") not in {"government", "retired government", "other"}:
            facts.pop("employment_type", None)
        if facts.get("citizenship_basis") == "naturalization":
            facts["citizenship_basis"] = "naturalisation"
        if facts.get("citizenship_basis") not in {"birth", "registration", "naturalisation", "other"}:
            facts.pop("citizenship_basis", None)
        if facts.get("rpo_address_jurisdiction") not in {"inside", "outside"}:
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
        help_ids = ["GOV-04" if facts.get("application_type") == "reissue" else "GOV-03"]
        for edge_result in edge_results:
            help_ids.extend(edge_result["source_ids"])
        if facts.get("scheme") == "tatkaal":
            help_ids.insert(0, "GOV-05")
            self._tatkaal(case, facts, groups, eligibility, gaps)
            if eligibility:
                groups.clear()
        if facts.get("non_ecr") == "yes":
            help_ids.append("GOV-09")
        if facts.get("application_type") == "reissue" and gaps:
            help_ids.append("GOV-02")
            if facts.get("employment_type") == "government":
                help_ids.extend(["GOV-11", "GOV-10"])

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
        return {"knowledge_version": self.catalog["version"], "scope": scope,
                "profile": profile, "questions": questions, "requirements": groups, "eligibility": eligibility,
                "findings": findings, "appointment": appointment, "days_to_appointment": days,
                "official_help": self.citations(list(dict.fromkeys(help_ids))),
                "coverage_gaps": list(dict.fromkeys(gaps)),
                "recommendations": self.applicable_guidance(facts, findings, groups) if include_recommendations else [],
                "disclosure": "PatraPilot is an independent preparation tool. Passport authorities decide document acceptance and issuance."}

    def _scope(self, facts: dict):
        gaps = []
        required = BASE_FIELDS.copy()
        eligibility_facts = [facts.get(field) for field in ("application_type", "scheme", "age")]
        if None in eligibility_facts:
            return "pending", required, ["Confirm application type, scheme and date of birth to identify the relevant checklist."]
        if facts.get("scheme") == "tatkaal":
            required.extend(["applicant_name_change", "rpo_address_jurisdiction"])
            if facts.get("application_type") == "reissue":
                required.extend(["reissue_reason", "relative_name_change"])
            elif facts["age"] >= 18:
                required.extend(["citizenship_basis", "non_ecr"])
                if facts.get("non_ecr") == "yes":
                    required.append("non_ecr_basis")
            return "partial", required, ["Tatkaal coverage includes the published additional document count, selected exclusions and verified fresh-application evidence. Check the full eligibility and remaining requirements with the official advisor."]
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
                if facts.get("non_ecr_basis") != "education":
                    gaps.append("Non-ECR evidence depends on the qualifying category. See Passport Seva’s Non-ECR list to establish the applicable evidence.")
        return "partial" if gaps else "baseline", required, gaps

    def _tatkaal(self, case, facts, groups, eligibility, gaps):
        if not self.tatkaal or not self._grounded(self.tatkaal):
            gaps.append("Source verification is incomplete for the Tatkaal document list.")
            return
        source_ids = self.tatkaal["source_ids"]
        for check in self.tatkaal["checks"]:
            if applies(facts, check["when"]) is True:
                eligibility.append({"status": "published_exclusion_matches_confirmed_fact", "text": check["text"],
                                    "source_ids": source_ids, "sources": self.citations(source_ids)})
        if eligibility or "age" not in facts or "application_type" not in facts:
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
