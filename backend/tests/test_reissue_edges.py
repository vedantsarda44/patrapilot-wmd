from pathlib import Path

from backend.app.knowledge import Knowledge
from backend.app.reissue_edges import reissue_edge


def facts(**overrides):
    baseline = {
        "application_type": "reissue",
        "scheme": "normal",
        "age": 36,
        "reissue_reason": "lost",
        "address_changed": "no",
        "particulars_changed": "no",
        "old_passport_copy_available": "no",
    }
    return {**baseline, **overrides}


def group_by_id(result):
    return {group["id"]: group for group in result["groups"]}


def test_lost_or_stolen_uses_row_d_documents_and_qualifies_annexure_f():
    result = reissue_edge(facts(reissue_reason="Passport stolen", old_passport_copy_available="yes"))

    groups = group_by_id(result)
    assert result["scope"] == "partial"
    assert {
        "reissue-lost-damaged-present-address",
        "reissue-lost-damaged-date-of-birth",
        "reissue-lost-stolen-police-report",
        "reissue-lost-damaged-annexure-f",
        "reissue-lost-stolen-prior-passport-copy",
    } <= set(groups)
    assert "GOV-02" in result["source_ids"]
    affidavit = groups["reissue-lost-damaged-annexure-f"]["options"][0]
    assert affidavit["manual_review"] is True
    assert "how and when" in affidavit["qualifier"]
    assert "police-station details" in affidavit["qualifier"]
    assert result["questions"] == []
    assert any("corresponding fresh-passport case" in gap for gap in result["gaps"])


def test_doc_29_is_only_added_when_prior_passport_copy_is_available():
    no_copy = reissue_edge(facts(reissue_reason="lost", old_passport_copy_available="no"))
    assert "reissue-lost-stolen-prior-passport-copy" not in group_by_id(no_copy)
    assert not any(item["field"] == "old_passport_copy_available" for item in no_copy["questions"])

    unknown = reissue_edge(facts(reissue_reason="stolen", old_passport_copy_available=None))
    assert "reissue-lost-stolen-prior-passport-copy" not in group_by_id(unknown)
    assert {item["field"] for item in unknown["questions"]} == {"old_passport_copy_available"}
    assert any("do not require it when it is unavailable" in gap for gap in unknown["gaps"])


def test_recognizable_damage_requires_all_three_row_c_conditions():
    base = facts(
        reissue_reason="damaged",
        passport_number_readable="yes",
        passport_name_legible="yes",
        passport_photo_intact="yes",
        address_changed="no",
    )
    result = reissue_edge(base)
    groups = group_by_id(result)
    assert result["scope"] == "partial"
    assert "reissue-damaged-recognizable-old-passport" in groups
    assert "reissue-lost-damaged-present-address" not in groups
    assert "reissue-lost-stolen-police-report" not in groups

    changed_address = reissue_edge({**base, "address_changed": "yes"})
    assert "reissue-lost-damaged-present-address" in group_by_id(changed_address)

    unknown_address = reissue_edge({**base, "address_changed": None})
    assert "reissue-lost-damaged-present-address" not in group_by_id(unknown_address)
    assert {item["field"] for item in unknown_address["questions"]} == {"address_changed"}

    exact_booklet_label = reissue_edge({
        **base,
        "reissue_reason": "Damaged Passport (Passport number is readable, name is legible and Photo is intact)",
    })
    assert "reissue-damaged-recognizable-old-passport" in group_by_id(exact_booklet_label)


def test_damaged_boundary_is_asked_instead_of_inferred_from_one_failed_condition():
    result = reissue_edge(facts(
        reissue_reason="damaged passport",
        passport_number_readable="no",
        passport_name_legible="yes",
        passport_photo_intact="yes",
        passport_damaged_beyond_recognition=None,
    ))
    assert result["scope"] == "pending"
    assert result["groups"] == []
    assert {item["field"] for item in result["questions"]} == {"passport_damaged_beyond_recognition"}
    assert any("does not define a more precise threshold" in gap for gap in result["gaps"])


def test_missing_damage_facts_surface_the_exact_profile_questions():
    result = reissue_edge(facts(reissue_reason="damaged", address_changed="no"))
    assert result["scope"] == "pending"
    assert result["groups"] == []
    assert {item["field"] for item in result["questions"]} == {
        "passport_number_readable",
        "passport_name_legible",
        "passport_photo_intact",
    }


def test_explicit_beyond_recognition_uses_row_d_but_keeps_copy_conditional():
    result = reissue_edge(facts(
        reissue_reason="damaged",
        passport_number_readable="no",
        passport_name_legible="yes",
        passport_photo_intact="yes",
        passport_damaged_beyond_recognition="yes",
        old_passport_copy_available="no",
    ))
    groups = group_by_id(result)
    assert "reissue-lost-stolen-police-report" in groups
    assert "reissue-lost-damaged-present-address" in groups
    assert "reissue-damaged-recognizable-old-passport" not in groups
    assert "reissue-lost-stolen-prior-passport-copy" not in groups
    assert result["questions"] == []


def test_conflicting_damage_classification_emits_no_document_group():
    result = reissue_edge(facts(
        reissue_reason="damaged",
        passport_number_readable="yes",
        passport_name_legible="yes",
        passport_photo_intact="yes",
        passport_damaged_beyond_recognition="yes",
    ))
    assert result["scope"] == "pending"
    assert result["groups"] == []
    assert {item["field"] for item in result["questions"]} == {"passport_damaged_beyond_recognition"}


def test_free_text_beyond_recognition_reason_needs_explicit_category_fact():
    result = reissue_edge(facts(
        reissue_reason="damaged beyond recognition",
        passport_number_readable="no",
        passport_name_legible="yes",
        passport_photo_intact="yes",
        passport_damaged_beyond_recognition=None,
    ))
    assert result["scope"] == "pending"
    assert result["groups"] == []
    assert {item["field"] for item in result["questions"]} == {"passport_damaged_beyond_recognition"}


def test_edge_is_limited_to_normal_adult_reissues():
    assert reissue_edge(facts(application_type="fresh")) is None
    assert reissue_edge(facts(scheme="tatkaal")) is None
    assert reissue_edge(facts(age=17)) is None
    assert reissue_edge(facts(reissue_reason="expiry")) is None


def test_missing_reissue_context_asks_before_emitting_any_groups():
    result = reissue_edge(facts(reissue_reason=None, scheme=None, age=None))
    assert result["scope"] == "pending"
    assert result["groups"] == []
    assert {item["field"] for item in result["questions"]} == {
        "scheme", "date_of_birth", "reissue_reason"
    }


def test_returned_groups_are_accepted_by_knowledge_group_builder():
    knowledge_dir = Path(__file__).resolve().parents[2] / "knowledge"
    knowledge = Knowledge(knowledge_dir)
    case = {"documents": []}
    result_sets = [
        (reissue_edge(facts(reissue_reason="lost", old_passport_copy_available="yes")),
         facts(reissue_reason="lost", old_passport_copy_available="yes")),
        (reissue_edge(facts(reissue_reason="damaged", passport_number_readable="yes",
                             passport_name_legible="yes", passport_photo_intact="yes",
                             address_changed="yes")),
         facts(reissue_reason="damaged", passport_number_readable="yes", passport_name_legible="yes",
               passport_photo_intact="yes", address_changed="yes")),
    ]
    for result, profile_facts in result_sets:
        built = [knowledge._group(group, case, profile_facts, True) for group in result["groups"]]
        assert len(built) == len(result["groups"])
        assert all(group["options"] and group["status"] == "no_matching_upload" for group in built)
        assert all(source_id in knowledge.sources for group in result["groups"]
                   for source_id in group["source_ids"])
