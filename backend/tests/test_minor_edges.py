from itertools import product
from pathlib import Path

from backend.app.knowledge import Knowledge
from backend.app.minor_edges import minor_edge


ROOT = Path(__file__).resolve().parents[2]


def common_facts(**overrides):
    facts = {
        "application_type": "fresh",
        "scheme": "normal",
        "age": 12,
        "citizenship_basis": "birth",
        "minor_situation": "ordinary",
        "minor_parental_consent": "both parents consent",
        "minor_parent_passport_status": "at least one parent has a valid passport with spouse name endorsed",
    }
    facts.update(overrides)
    return facts


def test_minor_edge_is_limited_to_fresh_normal_minors():
    assert minor_edge(common_facts(age=18)) is None
    assert minor_edge(common_facts(scheme="tatkaal")) is None
    assert minor_edge(common_facts(application_type="reissue")) is None


def test_missing_citizenship_basis_stays_partial_and_asks():
    result = minor_edge(common_facts(citizenship_basis=None))
    assert result["scope"] == "partial"
    assert result["groups"] == []
    assert result["questions"] == ["citizenship_basis"]


def test_common_both_parent_consent_branch_uses_annexure_d():
    result = minor_edge(common_facts())
    assert result["scope"] == "partial"
    assert {group["id"] for group in result["groups"]} == {
        "minor-parent-present-address",
        "minor-annexure-d-both-parents",
        "minor-parent-passport-copy",
    }
    annexure = next(group for group in result["groups"] if group["purpose"] == "minor_consent")
    assert annexure["options"][0]["type"] == "annexure_d"
    assert annexure["options"][0]["manual_review"] is True
    assert {"GOV-02", "GOV-06", "GOV-10", "GOV-22", "GOV-23"} <= set(result["source_ids"])
    attendance = next(item["text"] for item in result["appointment"] if item["source_ids"] == ["GOV-22"])
    assert "one parent carrying both parents' passports" in attendance
    assert "do not assume a pre-signed copy alone" in attendance
    assert "shall be present" in attendance
    assert any("Passport Office makes the final decision" in item["text"] for item in result["appointment"])


def test_one_parent_not_consenting_is_an_explicit_annexure_c_branch():
    result = minor_edge(common_facts(minor_parental_consent="one parent did not consent"))
    annexures = [group for group in result["groups"] if group["purpose"] == "minor_consent"]
    assert len(annexures) == 1
    assert annexures[0]["options"][0]["type"] == "annexure_c"
    assert "not a universal form" in annexures[0]["note"]
    assert any("explicit case where one parent has not given consent" in gap for gap in result["gaps"])


def test_special_family_situation_does_not_infer_annexure_c_or_d():
    result = minor_edge(common_facts(minor_situation="divorced parents",
                                     minor_parental_consent="one parent did not consent"))
    assert result["groups"] == []
    assert any("separate minor-document row" in gap for gap in result["gaps"])


def test_no_parent_passport_keeps_post_pv_document_conditional():
    result = minor_edge(common_facts(minor_parent_passport_status="neither parent has a valid passport"))
    assert "minor-parent-passport-copy" not in {group["id"] for group in result["groups"]}
    assert any("if post-police verification is required" in gap for gap in result["gaps"])


def test_valid_parent_passport_without_spouse_name_shows_source_listed_options():
    result = minor_edge(common_facts(
        minor_parent_passport_status="a parent has a valid passport but spouse name is not endorsed",
    ))
    group = next(group for group in result["groups"] if group["id"] == "minor-parent-passport-spouse-name-evidence")
    assert {option["type"] for option in group["options"]} == {"parent_passport", "marriage_certificate"}
    assert group["operator"] == "any"
    assert any("confirm the exact document route" in item["text"].casefold() for item in result["appointment"])


def test_full_validity_for_15_to_17_routes_to_its_own_branch():
    result = minor_edge(common_facts(age=16, minor_validity="full validity"))
    assert result["groups"] == []
    assert any("15–17-year-old seeking 10-year validity" in gap for gap in result["gaps"])
    assert len(result["appointment"]) == 1
    assert "pre-PV basis" in result["appointment"][0]["text"]
    assert "does not settle the separate official validity-wording conflict" in result["appointment"][0]["text"]
    assert result["appointment"][0]["source_ids"] == ["GOV-16", "GOV-17", "GOV-23"]


def test_minor_groups_are_accepted_by_knowledge_group_builder():
    result = minor_edge(common_facts())
    knowledge = Knowledge(ROOT / "knowledge")
    case = {"documents": []}
    facts = common_facts()
    processed = [knowledge._group(group, case, facts, True) for group in result["groups"]]
    assert all(group["sources"] for group in processed)
    assert all(group["status"] == "no_matching_upload" for group in processed)


def test_adoption_route_is_asked_before_any_adoption_checklist():
    result = minor_edge(common_facts(minor_situation="adopted"))
    assert result["groups"] == []
    assert result["questions"] == ["minor_adoption_route"]
    assert any("Indian parents or by foreign parents" in gap for gap in result["gaps"])


def test_indian_adoption_both_consent_branch_uses_only_its_verified_groups():
    result = minor_edge(common_facts(
        minor_situation="adopted",
        minor_adoption_route="adopted by indian parents",
    ))
    groups = {group["id"]: group for group in result["groups"]}
    assert set(groups) == {
        "minor-adoption-present-address",
        "minor-adoption-annexure-d-both-parents",
        "minor-adoption-evidence-indian-parents",
        "minor-adoption-parent-passport-document-24",
    }
    assert {option["type"] for option in groups["minor-adoption-evidence-indian-parents"]["options"]} == {
        "adoption_deed", "adoption_declaration",
    }
    assert groups["minor-adoption-evidence-indian-parents"]["operator"] == "any"
    assert all(option["manual_review"] for group in groups.values() for option in group["options"])
    assert any("selected Normal Fresh minor branch" in gap for gap in result["gaps"])
    assert not any("ordinary domestic Normal fresh-minor branch" in gap for gap in result["gaps"])
    attendance = next(item for item in result["appointment"] if item["source_ids"] == ["GOV-22"])
    assert "both parents, or either parent carrying both parents' passports" in attendance["text"]
    assert "does not establish why a particular PSK asked" in attendance["text"]


def test_indian_adoption_parent_passport_document_24_is_conditional():
    result = minor_edge(common_facts(
        minor_situation="adopted",
        minor_adoption_route="adopted by indian parents",
        minor_parent_passport_status="neither parent has a valid passport",
    ))
    group_ids = {group["id"] for group in result["groups"]}
    assert "minor-adoption-parent-passport-document-24" not in group_ids
    assert {"minor-adoption-present-address", "minor-adoption-evidence-indian-parents"} <= group_ids

    unknown = minor_edge(common_facts(
        minor_situation="adopted",
        minor_adoption_route="adopted by indian parents",
        minor_parent_passport_status="unsure",
    ))
    assert "minor-adoption-parent-passport-document-24" not in {group["id"] for group in unknown["groups"]}
    assert "minor_parent_passport_status" in unknown["questions"]


def test_adoption_nonconsent_and_foreign_conflict_fail_closed():
    indian_nonconsent = minor_edge(common_facts(
        minor_situation="adopted",
        minor_adoption_route="adopted by indian parents",
        minor_parental_consent="one parent did not consent",
    ))
    assert indian_nonconsent["groups"] == []
    assert any("has not verified the adoption-specific non-consent route" in item["text"]
               for item in indian_nonconsent["appointment"])

    foreign = minor_edge(common_facts(
        minor_situation="adopted",
        minor_adoption_route="adopted by foreign parents",
    ))
    assert foreign["groups"] == []
    assert any("lists differ" in item["text"] for item in foreign["appointment"])
    assert all(set(item["source_ids"]) == {"GOV-02", "GOV-03"} for item in foreign["appointment"])


def test_adopted_15_to_17_full_validity_stays_outside_partial_checklist():
    result = minor_edge(common_facts(
        age=16,
        minor_situation="adopted",
        minor_adoption_route="adopted by indian parents",
        minor_validity="full validity",
    ))
    assert result["groups"] == []
    assert any("15–17-year-old seeking 10-year validity" in gap for gap in result["gaps"])
    assert result["appointment"][0]["source_ids"] == ["GOV-16", "GOV-17", "GOV-23"]


def test_adoption_route_consent_passport_and_validity_cross_product_fails_closed():
    routes = ("adopted by indian parents", "adopted by foreign parents", "unsure")
    consents = (
        "both parents consent", "one parent did not consent", "consent not possible", "unsure",
    )
    passports = (
        "at least one parent has a valid passport with spouse name endorsed",
        "a parent has a valid passport but spouse name is not endorsed",
        "neither parent has a valid passport", "unsure",
    )
    age_validities = ((12, None), (16, "short validity"), (16, "full validity"), (16, "unsure"))
    core_groups = {
        "minor-adoption-present-address",
        "minor-adoption-annexure-d-both-parents",
        "minor-adoption-evidence-indian-parents",
    }

    for route, consent, passport, (age, validity) in product(routes, consents, passports, age_validities):
        facts = common_facts(
            age=age,
            minor_situation="adopted",
            minor_adoption_route=route,
            minor_parental_consent=consent,
            minor_parent_passport_status=passport,
        )
        if validity:
            facts["minor_validity"] = validity
        result = minor_edge(facts)
        groups = {group["id"] for group in result["groups"]}
        adoption_groups = groups & (core_groups | {"minor-adoption-parent-passport-document-24"})

        if route == "adopted by foreign parents":
            assert not adoption_groups
            assert any("lists differ" in item["text"] for item in result["appointment"])
        elif route == "unsure":
            assert not adoption_groups
            assert "minor_adoption_route" in result["questions"]
        elif consent == "unsure":
            assert not adoption_groups
            assert "minor_parental_consent" in result["questions"]
        elif consent != "both parents consent":
            assert not adoption_groups
            assert any("adoption-specific non-consent route" in item["text"]
                       for item in result["appointment"])
        elif age >= 15 and validity != "short validity":
            assert not adoption_groups
            if validity == "full validity":
                assert any("15–17-year-old seeking 10-year validity" in gap for gap in result["gaps"])
            else:
                assert "minor_validity" in result["questions"]
        else:
            assert core_groups <= adoption_groups
            assert ("minor-adoption-parent-passport-document-24" in adoption_groups) == (
                passport == "at least one parent has a valid passport with spouse name endorsed"
            )
            if passport == "unsure":
                assert "minor_parent_passport_status" in result["questions"]
