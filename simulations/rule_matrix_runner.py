"""Exercise thousands of distinct synthetic rule-input combinations.

This is a deterministic requirements-engine stress check, not an accuracy
estimate and not a simulation of Passport Seva acceptance. It uses no uploaded
files, user data, network services, providers, or Flagsmith traffic.
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import hashlib
import json
from pathlib import Path
import random
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.knowledge import Knowledge  # noqa: E402


TODAY = date.today()
AGES = (1, 7, 14, 15, 16, 17, 18, 21, 35, 50, 51, 65, 89)
APPLICATIONS = ("fresh", "reissue")
SCHEMES = ("normal", "tatkaal")
EMPLOYMENTS = ("government", "retired government", "other")
CITIZENSHIP = ("birth", "registration", "naturalisation", "other")
CONSENTS = ("both parents consent", "one parent did not consent", "consent not possible", "unsure")
FAMILIES = (
    "ordinary", "divorced parents", "separated parents", "one parent deceased", "single parent",
    "born out of wedlock", "adopted", "surrogacy", "legal guardian", "child of government employee",
    "parents resident abroad", "staying away from parents", "naga origin", "jammu and kashmir origin", "other",
)
PARENT_PASSPORTS = (
    "at least one parent has a valid passport with spouse name endorsed",
    "a parent has a valid passport but spouse name is not endorsed",
    "neither parent has a valid passport", "unsure",
)
REASONS = ("expiry", "short validity", "exhausted pages", "lost", "stolen", "damaged", "other")


def date_for_age(age: int, rng: random.Random | None = None) -> str:
    if rng is None:
        return TODAY.replace(year=TODAY.year - age, month=1, day=1).isoformat()
    month = rng.randint(1, 12)
    day = rng.randint(1, 28)
    year = TODAY.year - age
    if (month, day) > (TODAY.month, TODAY.day):
        year -= 1
    return date(year, month, day).isoformat()


def case_fields(index: int, rng: random.Random, *, focus_minor: bool = False,
                focus_non_ecr: bool = False) -> dict[str, str]:
    age = (rng.choice((1, 7, 14, 15, 16, 17)) if focus_minor
           else rng.choice((18, 21, 35, 50, 51, 65)) if focus_non_ecr
           else rng.choice(AGES))
    app = "fresh" if focus_minor or focus_non_ecr else rng.choice(APPLICATIONS)
    scheme = "normal" if focus_minor else rng.choice(SCHEMES)
    fields = {
        "applicant_name": f"SYNTHETIC MATRIX APPLICANT {index:05d}",
        "date_of_birth": date_for_age(age, rng if focus_non_ecr else None),
        "application_type": app,
        "scheme": scheme,
        "present_address": f"SYNTHETIC MATRIX ADDRESS {index:05d}",
    }
    if age < 18:
        fields["applicant_name_change"] = rng.choice(("no", "no", "yes"))
        nonordinary_families = tuple(family for family in FAMILIES if family != "ordinary")
        fields["minor_situation"] = rng.choice(("ordinary", "ordinary", "ordinary", *nonordinary_families)) if focus_minor else rng.choice(FAMILIES)
        if fields["minor_situation"] == "adopted":
            fields["minor_adoption_route"] = rng.choice((
                "adopted by indian parents", "adopted by indian parents",
                "adopted by foreign parents", "unsure",
            ))
        fields["minor_parental_consent"] = rng.choice(CONSENTS)
        fields["minor_parent_passport_status"] = rng.choice(PARENT_PASSPORTS)
        if age >= 15:
            choices = ("short validity", "short validity", "short validity", "full validity", "unsure") if focus_minor else ("short validity", "full validity", "unsure")
            fields["minor_validity"] = rng.choice(choices)
        fields["citizenship_basis"] = rng.choice(("birth", "birth", "birth", "registration", "naturalisation", "other")) if focus_minor else rng.choice(CITIZENSHIP)
    elif focus_non_ecr:
        fields["employment_type"] = "other"
        fields["applicant_name_change"] = rng.choice(("yes", "no"))
        fields["citizenship_basis"] = "birth"
        fields["non_ecr"] = "yes"
        fields["non_ecr_basis"] = rng.choice((
            "education", "age over 50", "diploma", "nursing", "professional_degree",
            "permanent_immigration_visa", "overseas_stay_over_three_years", "seaman_cdc", "another basis",
        ))
    else:
        fields["employment_type"] = rng.choice(EMPLOYMENTS)
        fields["applicant_name_change"] = rng.choice(("yes", "no"))
        fields["citizenship_basis"] = rng.choice(CITIZENSHIP)
        fields["non_ecr"] = rng.choice(("yes", "no"))
        if fields["non_ecr"] == "yes":
            fields["non_ecr_basis"] = rng.choice((
                "education", "education", "age over 50", "diploma", "nursing", "professional_degree",
                "permanent_immigration_visa", "overseas_stay_over_three_years", "seaman_cdc", "another basis",
            ))
        if app == "fresh" and scheme == "normal" and fields["applicant_name_change"] == "yes":
            fields["fresh_name_change_type"] = rng.choice(("marriage_surname", "other_change", "unsure"))
    if scheme == "tatkaal":
        fields["rpo_address_jurisdiction"] = rng.choice(("inside", "outside"))
        fields["applicant_name_change"] = rng.choice(("yes", "no"))
        if app == "fresh" and age >= 18 and fields["applicant_name_change"] == "yes":
            fields["fresh_name_change_type"] = rng.choice(("marriage_surname", "other_change", "unsure"))
        fields["tatkaal_background_screen"] = rng.choice(("no", "no", "yes", "unsure"))
        fields["tatkaal_origin_screen"] = rng.choice(("no", "no", "yes", "unsure"))
        if app == "reissue":
            fields["relative_name_change"] = rng.choice(("yes", "no"))
            if fields["applicant_name_change"] == "yes":
                fields["reissue_name_change_type"] = rng.choice((
                    "marriage", "divorce_or_separation", "remarriage", "phonetic_discrepancy",
                    "major_change", "government_employee", "spouse_name_addition", "unsure",
                ))
            if fields["relative_name_change"] == "yes":
                fields["relative_name_change_type"] = rng.choice(("father_or_mother", "spouse", "unsure"))
            fields["tatkaal_reissue_change_screen"] = rng.choice(("no", "no", "yes", "unsure"))
        else:
            fields["tatkaal_fresh_category_screen"] = rng.choice(("no", "no", "yes", "unsure"))
        if age < 18:
            fields["tatkaal_minor_annexure_c_screen"] = rng.choice(("no", "no", "yes", "unsure"))
    if app == "reissue":
        reason = rng.choice(REASONS)
        fields["reissue_reason"] = reason
        fields["address_changed"] = rng.choice(("yes", "no"))
        fields["particulars_changed"] = rng.choice(("yes", "no"))
        if fields["particulars_changed"] == "yes" and scheme == "normal":
            fields["applicant_name_change"] = rng.choice(("yes", "no"))
            fields["relative_name_change"] = rng.choice(("yes", "no"))
            if fields["applicant_name_change"] == "yes":
                fields["reissue_name_change_type"] = rng.choice((
                    "marriage", "divorce_or_separation", "remarriage", "phonetic_discrepancy",
                    "major_change", "government_employee", "spouse_name_addition", "unsure",
                ))
            if fields["relative_name_change"] == "yes":
                fields["relative_name_change_type"] = rng.choice(("father_or_mother", "spouse", "unsure"))
        if (fields["particulars_changed"] == "yes"
                and fields.get("applicant_name_change") == "no"
                and fields.get("relative_name_change") == "no"):
            fields["reissue_particular_change_type"] = rng.choice((
                "sex", "appearance", "date_of_birth", "place_of_birth", "signature",
                "ecr_deletion", "multiple_or_unsure",
            ))
        elif fields["particulars_changed"] == "yes":
            fields["reissue_particular_change_type"] = rng.choice((
                "no_additional_change", "sex", "appearance", "date_of_birth", "place_of_birth",
                "signature", "ecr_deletion", "multiple_or_unsure",
            ))
        if reason == "expiry":
            fields["expiry_over_three_years"] = rng.choice(("yes", "no"))
    return fields


def eligible_minor_edge_input(fields: dict[str, str]) -> bool:
    age = (TODAY - date.fromisoformat(fields["date_of_birth"])).days // 365
    return (
        age < 18 and fields["application_type"] == "fresh" and fields["scheme"] == "normal"
        and fields.get("citizenship_basis") == "birth"
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=20261203)
    parser.add_argument("--today", type=date.fromisoformat, default=date.today(), metavar="YYYY-MM-DD",
                        help="Scenario date for reproducible age and date-dependent cases (default: today).")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.count < 1 or args.count > 100000:
        parser.error("--count must be between 1 and 100000")
    if args.today > date.today():
        parser.error("--today cannot be in the future")

    global TODAY
    TODAY = args.today
    if args.output is None:
        args.output = ROOT / "simulations" / f"rule_matrix_report_{TODAY.isoformat()}.json"

    knowledge = Knowledge(ROOT / "knowledge")
    verified = {key for key, source in knowledge.sources.items() if source.get("verification") == "verified"}
    rng = random.Random(args.seed)
    unique: set[tuple] = set()
    unique_rule_profiles: set[tuple] = set()
    scopes: Counter[str] = Counter()
    group_counts: Counter[str] = Counter()
    minor_branches: Counter[str] = Counter()
    adoption_routes: Counter[str] = Counter()
    tatkaal_screen_states: Counter[str] = Counter()
    name_change_routes: Counter[str] = Counter()
    reissue_particular_routes: Counter[str] = Counter()
    non_ecr_basis_claims: Counter[str] = Counter()
    non_ecr_group_occurrences: Counter[str] = Counter()
    failures: list[dict] = []
    started = time.perf_counter()
    attempts = 0

    while len(unique) < args.count:
        attempts += 1
        if attempts > args.count * 100:
            raise RuntimeError("Could not generate the requested number of distinct synthetic profiles.")
        next_index = len(unique) + 1
        focus_minor = next_index <= round(args.count * 0.4)
        focus_non_ecr = round(args.count * 0.4) < next_index <= round(args.count * 0.7)
        fields = case_fields(next_index, rng, focus_minor=focus_minor, focus_non_ecr=focus_non_ecr)
        signature = tuple(sorted(fields.items()))
        rule_signature = tuple(sorted((key, value) for key, value in fields.items()
                                      if key not in {"applicant_name", "present_address"}))
        if signature in unique or rule_signature in unique_rule_profiles:
            continue
        unique.add(signature)
        unique_rule_profiles.add(rule_signature)
        case = {"id": f"matrix-{len(unique):05d}", "confirmed": fields, "documents": [], "messages": [],
                "synthetic_fixture": True}
        try:
            report = knowledge.report(case, TODAY)
        except Exception as exc:  # report all unexpected engine failures in the artifact
            failures.append({"case": len(unique), "error_type": type(exc).__name__})
            continue

        app = fields["application_type"]
        scheme = fields["scheme"]
        age = (TODAY - date.fromisoformat(fields["date_of_birth"])).days // 365
        scopes[report["scope"]] += 1
        if fields.get("non_ecr") == "yes":
            non_ecr_basis_claims[fields.get("non_ecr_basis", "missing")] += 1
        ids = set()
        for group in report["requirements"]:
            group_counts[group["id"]] += 1
            non_ecr_group_claims = {
                "fresh-non-ecr": "education",
                "fresh-non-ecr-age-over-50": "age over 50",
                "fresh-non-ecr-diploma-holder": "diploma",
                "fresh-non-ecr-nursing-qualification": "nursing",
                "fresh-non-ecr-professional-degree-holder": "professional_degree",
                "fresh-non-ecr-permanent-immigration-visa-holder": "permanent_immigration_visa",
                "fresh-non-ecr-overseas-stay-over-three-years": "overseas_stay_over_three_years",
                "fresh-non-ecr-seaman-cdc-holder": "seaman_cdc",
            }
            group_id = group["id"]
            if group_id in non_ecr_group_claims:
                non_ecr_group_occurrences[group_id] += 1
                expected_basis = non_ecr_group_claims[group_id]
                route_matches = (
                    fields.get("non_ecr_basis") == expected_basis
                    or expected_basis == "age over 50" and fields.get("non_ecr_basis") == "age_over_50"
                )
                if (app != "fresh" or scheme not in {"normal", "tatkaal"} or age < 18
                        or fields.get("non_ecr") != "yes" or not route_matches):
                    failures.append({"case": len(unique), "invariant": "non_ecr_group_matches_fresh_adult_claimed_route"})
                if group_id == "fresh-non-ecr-age-over-50" and age < 51:
                    failures.append({"case": len(unique), "invariant": "age_over_50_group_requires_age_51_plus"})
                if group_id in {
                    "fresh-non-ecr-diploma-holder", "fresh-non-ecr-nursing-qualification",
                    "fresh-non-ecr-professional-degree-holder", "fresh-non-ecr-permanent-immigration-visa-holder",
                    "fresh-non-ecr-overseas-stay-over-three-years", "fresh-non-ecr-seaman-cdc-holder",
                } and (not group["options"] or not all(option.get("manual_review") is True for option in group["options"])):
                    failures.append({"case": len(unique), "invariant": "new_non_ecr_routes_force_manual_review"})
                if group_id == "fresh-non-ecr-overseas-stay-over-three-years" and (
                    group["operator"] != "all" or group.get("minimum") != 2
                    or [option["type"] for option in group["options"]] != [
                        "passport_pages_travel_history", "overseas_travel_statement"
                    ]
                ):
                    failures.append({"case": len(unique), "invariant": "overseas_stay_requires_both_evidence_types"})
            source_ids = set(group.get("source_ids", []))
            ids |= source_ids
            if len(group.get("sources", [])) != len(source_ids) or not source_ids <= verified:
                failures.append({"case": len(unique), "invariant": "requirement_citations_verified"})
        for item in report.get("appointment", []):
            source_ids = {source["id"] for source in item.get("sources", [])}
            ids |= source_ids
            if len(source_ids) != len(item.get("source_ids", [])) or not source_ids <= verified:
                failures.append({"case": len(unique), "invariant": "appointment_citations_verified"})
        if not ids <= verified:
            failures.append({"case": len(unique), "invariant": "only_verified_sources"})
        if (app == "fresh" and age >= 18 and fields.get("non_ecr") == "yes"
                and fields.get("non_ecr_basis") == "another basis"
                and any(group.get("purpose") == "non_ecr" for group in report["requirements"])):
            failures.append({"case": len(unique), "invariant": "unsupported_non_ecr_basis_does_not_guess_evidence"})

        for item in report.get("name_change_guidance", []):
            name_change_routes[item["id"]] += 1
            source_ids = set(item.get("source_ids", []))
            observed_source_ids = {source["id"] for source in item.get("sources", [])}
            if observed_source_ids != source_ids or not source_ids <= verified:
                failures.append({"case": len(unique), "invariant": "name_change_guidance_citations_verified"})
        for item in report.get("reissue_particular_guidance", []):
            reissue_particular_routes[item["id"]] += 1
            source_ids = set(item.get("source_ids", []))
            observed_source_ids = {source["id"] for source in item.get("sources", [])}
            if observed_source_ids != source_ids or not source_ids <= verified:
                failures.append({"case": len(unique), "invariant": "reissue_particular_guidance_citations_verified"})
        if fields.get("applicant_name_change") == "yes" or fields.get("relative_name_change") == "yes":
            if scheme == "tatkaal" and any(
                item.get("purpose") == "tatkaal_additional_documents" for item in report["requirements"]
            ):
                failures.append({"case": len(unique), "invariant": "tatkaal_name_change_hides_count"})
            if app == "fresh" and scheme == "normal" and report["scope"] == "baseline":
                failures.append({"case": len(unique), "invariant": "name_change_cannot_claim_baseline"})

        if scheme == "tatkaal":
            tatkaal_group = any(item.get("purpose") == "tatkaal_additional_documents"
                                for item in report["requirements"])
            required_screens = ["tatkaal_background_screen", "tatkaal_origin_screen"]
            if app == "fresh":
                required_screens.append("tatkaal_fresh_category_screen")
            else:
                required_screens.append("tatkaal_reissue_change_screen")
            if age < 18:
                required_screens.append("tatkaal_minor_annexure_c_screen")
            screen_values = [fields.get(field) for field in required_screens]
            if any(value in {"yes", "unsure"} for value in screen_values):
                tatkaal_screen_states["positive_or_unsure"] += 1
                if tatkaal_group:
                    failures.append({"case": len(unique), "invariant": "tatkaal_positive_screen_hides_count"})
            elif any(value is None for value in screen_values):
                tatkaal_screen_states["missing"] += 1
                if tatkaal_group:
                    failures.append({"case": len(unique), "invariant": "tatkaal_missing_screen_hides_count"})
            else:
                tatkaal_screen_states["clear"] += 1
                direct_exclusion = (
                    fields.get("applicant_name_change") == "yes"
                    or fields.get("rpo_address_jurisdiction") == "outside"
                    or app == "reissue" and fields.get("relative_name_change") == "yes"
                    or app == "fresh" and fields.get("citizenship_basis") in {"registration", "naturalisation"}
                    or app == "reissue" and fields.get("reissue_reason") in {"lost", "stolen", "short validity"}
                    or app == "reissue" and fields.get("reissue_particular_change_type") in {
                        "sex", "appearance", "date_of_birth", "place_of_birth", "signature", "multiple_or_unsure",
                    }
                    or app == "reissue" and fields.get("particulars_changed") == "yes"
                    and fields.get("applicant_name_change") == "no"
                    and fields.get("relative_name_change") == "no"
                    and fields.get("reissue_particular_change_type") is None
                    or app == "reissue" and fields.get("particulars_changed") == "yes"
                    and fields.get("applicant_name_change") == "no"
                    and fields.get("relative_name_change") == "no"
                    and fields.get("reissue_particular_change_type") == "no_additional_change"
                )
                if tatkaal_group and direct_exclusion:
                    failures.append({"case": len(unique), "invariant": "tatkaal_route_fact_clear_before_count"})

            if fields.get("applicant_name_change") == "yes" or fields.get("relative_name_change") == "yes":
                guidance_ids = {item.get("id") for item in report.get("name_change_guidance", [])}
                expected_route = "tatkaal_route_conflict"
                if app == "fresh" and age >= 18 and fields.get("fresh_name_change_type") == "other_change":
                    expected_route = "tatkaal_route_excluded"
                elif app == "reissue" and fields.get("applicant_name_change") == "yes" and fields.get("relative_name_change") != "yes" and fields.get("reissue_name_change_type") == "major_change":
                    expected_route = "tatkaal_route_excluded"
                elif app == "reissue" and fields.get("relative_name_change") == "yes" and fields.get("applicant_name_change") != "yes" and fields.get("relative_name_change_type") == "father_or_mother":
                    expected_route = "tatkaal_route_excluded"
                if expected_route not in guidance_ids:
                    failures.append({"case": len(unique), "invariant": "tatkaal_name_change_route_matches_selected_row",
                                     "expected": expected_route, "observed": sorted(guidance_ids),
                                     "facts": fields.copy()})

        if eligible_minor_edge_input(fields):
            consent = fields["minor_parental_consent"]
            family = fields["minor_situation"]
            parent_passport = fields["minor_parent_passport_status"]
            found = {group["id"] for group in report["requirements"]}
            age_requires_unresolved_validity = age >= 15 and fields.get("minor_validity") != "short validity"
            if family != "ordinary" and found & {"minor-annexure-c-one-parent-not-consenting", "minor-annexure-d-both-parents"}:
                failures.append({"case": len(unique), "invariant": "special_family_not_mapped_to_annexure"})
            if family == "ordinary" and age_requires_unresolved_validity and found & {
                "minor-parent-present-address", "minor-annexure-c-one-parent-not-consenting",
                "minor-annexure-d-both-parents", "minor-parent-passport-copy",
                "minor-parent-passport-spouse-name-evidence",
            }:
                failures.append({"case": len(unique), "invariant": "ordinary_minor_unresolved_validity_withholds_minor_groups"})
            if (family == "ordinary" and not age_requires_unresolved_validity
                    and consent in {"both parents consent", "one parent did not consent"}
                    and parent_passport != "unsure"):
                expected_form = "minor-annexure-d-both-parents" if consent == "both parents consent" else "minor-annexure-c-one-parent-not-consenting"
                if expected_form not in found:
                    failures.append({"case": len(unique), "invariant": "ordinary_minor_consent_branch"})
                expected_parent_group = {
                    PARENT_PASSPORTS[0]: "minor-parent-passport-copy",
                    PARENT_PASSPORTS[1]: "minor-parent-passport-spouse-name-evidence",
                }.get(parent_passport)
                actual_parent_groups = found & {"minor-parent-passport-copy", "minor-parent-passport-spouse-name-evidence"}
                if (expected_parent_group and expected_parent_group not in actual_parent_groups) or (
                    parent_passport == PARENT_PASSPORTS[2] and actual_parent_groups
                ):
                    failures.append({"case": len(unique), "invariant": "parent_passport_branch"})
            if family == "adopted":
                route = fields.get("minor_adoption_route", "missing")
                adoption_routes[f"{route}|{consent}|{parent_passport}"] += 1
                adoption_groups = found & {
                    "minor-adoption-present-address", "minor-adoption-annexure-d-both-parents",
                    "minor-adoption-evidence-indian-parents", "minor-adoption-parent-passport-document-24",
                }
                questions = {item["field"] for item in report.get("questions", [])}
                gaps = report.get("coverage_gaps", [])
                conflict_notes = [item for item in report.get("appointment", []) if "lists differ" in item["text"]]
                if route == "adopted by foreign parents":
                    if adoption_groups or not conflict_notes or not any("foreign-parent adoption" in gap for gap in gaps):
                        failures.append({"case": len(unique), "invariant": "foreign_adoption_conflict_fails_closed"})
                    if conflict_notes and {source["id"] for source in conflict_notes[0].get("sources", [])} != {"GOV-02", "GOV-03"}:
                        failures.append({"case": len(unique), "invariant": "foreign_adoption_conflict_citations"})
                elif route == "unsure":
                    if adoption_groups or "minor_adoption_route" not in questions:
                        failures.append({"case": len(unique), "invariant": "unknown_adoption_route_asks"})
                elif route == "adopted by indian parents":
                    expected_core = {
                        "minor-adoption-present-address", "minor-adoption-annexure-d-both-parents",
                        "minor-adoption-evidence-indian-parents",
                    }
                    route_blocked = (
                        consent != "both parents consent"
                        or age_requires_unresolved_validity
                    )
                    if route_blocked and adoption_groups:
                        failures.append({"case": len(unique), "invariant": "indian_adoption_unresolved_route_withholds_groups"})
                    elif not route_blocked and not expected_core <= adoption_groups:
                        failures.append({"case": len(unique), "invariant": "indian_adoption_both_consent_core_groups"})
                    expected_doc24 = (
                        not route_blocked
                        and parent_passport == PARENT_PASSPORTS[0]
                    )
                    if ("minor-adoption-parent-passport-document-24" in adoption_groups) != expected_doc24:
                        failures.append({"case": len(unique), "invariant": "adoption_parent_passport_is_conditional"})
                    if not route_blocked and parent_passport == "unsure" and "minor_parent_passport_status" not in questions:
                        failures.append({"case": len(unique), "invariant": "unknown_adoption_parent_passport_asks"})
                    if consent in {"one parent did not consent", "consent not possible"} and not any(
                        "adoption-specific non-consent route" in item["text"]
                        for item in report.get("appointment", [])
                    ):
                        failures.append({"case": len(unique), "invariant": "adoption_nonconsent_fails_closed"})
            minor_branches[f"{family}|{consent}|{parent_passport}"] += 1

    elapsed = round(time.perf_counter() - started, 3)
    report_data = {
        "report_version": "1.7",
        "status": "passed" if not failures else "failed",
        "generated_at": date.today().isoformat(),
        "scenario_today": TODAY.isoformat(),
        "knowledge_version": knowledge.catalog["version"],
        "coverage_version": json.loads(
            (ROOT / "knowledge" / "coverage.json").read_text(encoding="utf-8-sig")
        )["version"],
        "seed": args.seed,
        "requested_cases": args.count,
        "distinct_input_profiles": len(unique),
        "distinct_rule_profiles_excluding_identity": len(unique_rule_profiles),
        "generation_attempts": attempts,
        "evaluations_per_second": round(args.count / elapsed, 2) if elapsed else None,
        "elapsed_seconds": elapsed,
        "scope_counts": dict(sorted(scopes.items())),
        "requirement_group_occurrences": dict(sorted(group_counts.items())),
        "non_ecr_basis_claims": dict(sorted(non_ecr_basis_claims.items())),
        "non_ecr_group_occurrences": dict(sorted(non_ecr_group_occurrences.items())),
        "ordinary_minor_branch_cases": sum(minor_branches.values()),
        "ordinary_minor_branch_combinations": len(minor_branches),
        "adoption_branch_cases": sum(adoption_routes.values()),
        "adoption_branch_combinations": len(adoption_routes),
        "adoption_route_counts": dict(sorted(adoption_routes.items())),
        "tatkaal_screen_states": dict(sorted(tatkaal_screen_states.items())),
        "name_change_route_counts": dict(sorted(name_change_routes.items())),
        "reissue_particular_route_counts": dict(sorted(reissue_particular_routes.items())),
        "registered_verified_sources": len(verified),
        "failed_invariants": len(failures),
        "failure_examples": failures[:20],
        "source_registry_sha256": hashlib.sha256((ROOT / "knowledge" / "sources.json").read_bytes()).hexdigest(),
        "known_limitations": [
            "Synthetic rule-input combinations only; no uploaded files or OCR were evaluated.",
            "A passing run means deterministic reports completed and selected invariants held; it is not a passport-approval accuracy rate.",
            "The rule registry remains a prioritized partial slice and does not represent every Passport Seva or regional branch.",
            "Adoption checks cover only selected Indian-parent, both-parent-consent routes; foreign-parent source conflicts and other adoption combinations fail closed.",
            "Non-ECR checks cover only selected adult Fresh applicant-only evidence comparisons. They verify route scoping, citation integrity, and manual-review behavior, not eligibility, document quality, recognition, or acceptance.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report_data, ensure_ascii=False, indent=2))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
