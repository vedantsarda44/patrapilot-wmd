from __future__ import annotations

from io import BytesIO
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import extraction


def _pdf(text: str, pages: int = 1, **kwargs: object) -> bytes:
    fitz = pytest.importorskip("fitz")
    document = fitz.open()
    for _ in range(pages):
        page = document.new_page()
        page.insert_text((48, 48), text, fontsize=10)
    contents = document.tobytes(**kwargs)
    document.close()
    return contents


def _png(width: int = 640, height: int = 320) -> bytes:
    image = Image.new("RGB", (width, height), "white")
    output = BytesIO()
    image.save(output, format="PNG")
    image.close()
    return output.getvalue()


def test_extracts_labelled_fields_from_pdf_bytes_with_provenance() -> None:
    data = _pdf(
        "\n".join(
            [
                "Passport Application Form",
                "Applicant Name: Ananya Mehta",
                "Date of Birth: 14/03/2000",
                "Father's Name: Raj Mehta",
                "Mother's Name: Nita Mehta",
                "Present Address: 12 Example Road, Pune",
                "PIN Code: 411001",
                "Application Type: Reissue",
                "Scheme: Tatkaal",
                "Appointment Date: 2026-11-29",
                "Appointment Centre: PSK Pune",
                "Reason for Reissue: Passport expired",
            ]
        )
    )

    result = extraction.extract(data)

    assert result["type"] == "application"
    assert result["type_source"] == "content_inferred"
    assert result["status"] == "complete"
    assert result["fields"]["applicant_name"]["value"] == "Ananya Mehta"
    assert result["fields"]["date_of_birth"]["value"] == "2000-03-14"
    assert result["fields"]["father_name"]["value"] == "Raj Mehta"
    assert result["fields"]["mother_name"]["value"] == "Nita Mehta"
    assert result["fields"]["present_address"]["value"] == "12 Example Road, Pune"
    assert result["fields"]["pin"]["value"] == "411001"
    assert result["fields"]["application_type"]["value"] == "reissue"
    assert result["fields"]["scheme"]["value"] == "tatkaal"
    assert result["fields"]["appointment_date"]["value"] == "2026-11-29"
    assert result["fields"]["appointment_location"]["value"] == "PSK Pune"
    assert result["fields"]["reissue_reason"]["value"] == "Passport expired"
    assert result["fields"]["applicant_name"]["page"] == 1
    assert result["fields"]["applicant_name"]["method"] == "native_text"
    assert result["fields"]["applicant_name"]["source_label"] == "Applicant Name"


def test_supplied_type_is_recorded_as_user_assertion_and_conflict_is_visible() -> None:
    data = _pdf("Appointment Receipt\nApplicant Name: Asha Rao\nAppointment Date: 2026-12-01")

    result = extraction.extract(data, document_type="application")

    assert result["type"] == "application"
    assert result["type_source"] == "user_assertion"
    assert result["document_type_assertion"] == "application"
    assert any("user assertion" in warning and "receipt" in warning for warning in result["warnings"])
    assert result["status"] == "needs_review"


@pytest.mark.parametrize(
    "reference_text",
    [
        "INSTRUCTIONS FOR FILLING OF PASSPORT APPLICATION FORM AND SUPPLEMENTARY FORM. "
        "Passport is issued under the Passports Act, 1967. Applicant Name: Sample Person. "
        "Date of Birth: 01/02/2000. Present Address: Example Road.",
        "Citizen's Charter – Ministry of External Affairs. Passport service fees. "
        "Aadhaar may be referred to on the Passport Seva portal.",
        "THE GAZETTE OF INDIA EXTRAORDINARY. Regd. No. D.L.-33004/99. G.S.R. 156(E). "
        "Passport (Amendment) Rules, 2025. Date of Birth evidence is listed in this rule.",
    ],
    ids=("instruction-booklet", "citizens-charter", "passport-rules-gazette"),
)
def test_public_passport_reference_material_never_becomes_applicant_fields(reference_text: str) -> None:
    result = extraction.extract(_pdf(reference_text))

    assert result["type"] == "other"
    assert result["fields"] == {}
    assert result["status"] == "needs_review"
    assert any("No applicant fields were extracted" in warning for warning in result["warnings"])


def test_explicit_type_does_not_override_public_reference_safety_guard() -> None:
    result = extraction.extract(
        _pdf("INSTRUCTIONS FOR FILLING OF PASSPORT APPLICATION FORM. Applicant Name: Sample Person."),
        document_type="application",
    )

    assert result["type"] == "application"
    assert result["type_source"] == "user_assertion"
    assert result["fields"] == {}
    assert any("No applicant fields were extracted" in warning for warning in result["warnings"])


@pytest.mark.parametrize("spelling", ["Tatkaal", "Tatkal"])
def test_tatkaal_undertaking_is_not_mistaken_for_the_spouse_passport_it_mentions(spelling: str) -> None:
    result = extraction.extract(
        _pdf(
            f"Undertaking for {spelling} Scheme. Spouse's passport copy (first and last page) "
            "mentioning applicant's name as spouse of the passport."
        )
    )

    assert result["type"] == "tatkaal_undertaking"
    assert result["fields"] == {}
    assert result["status"] == "needs_review"
    assert any("review any completed selections manually" in warning for warning in result["warnings"])


def test_personal_gazette_notice_is_not_discarded_as_a_passport_rules_gazette() -> None:
    text = "THE GAZETTE OF INDIA EXTRAORDINARY. Public notice: I, Sample Person, change my name."

    assert extraction._looks_like_public_reference_material(text) is False


def test_ambiguous_numeric_date_is_not_silently_normalized() -> None:
    result = extraction.extract(
        _pdf("Date of Birth: 03/04/2000\nApplicant Name: Asha Rao\nFather's Name: Ravi Rao"),
        document_type="application",
    )
    field = result["fields"]["date_of_birth"]

    assert field["value"] is None
    assert field["ambiguous"] is True
    assert set(field["candidates"]) == {"2000-04-03", "2000-03-04"}
    assert result["status"] == "needs_review"
    assert any("ambiguous between day-first and month-first" in warning for warning in result["warnings"])


def test_disagreeing_labelled_names_are_returned_as_ambiguous() -> None:
    data = _pdf("Applicant Name: Asha Rao\nApplicant Name: Asha Roy")

    result = extraction.extract(data, document_type="application")

    assert result["fields"]["applicant_name"]["value"] is None
    assert result["fields"]["applicant_name"]["ambiguous"] is True
    assert set(result["fields"]["applicant_name"]["candidates"]) == {"Asha Rao", "Asha Roy"}


def test_bare_holder_name_on_bank_passbook_is_not_assigned_to_applicant() -> None:
    data = _pdf("Bank Passbook\nName: Pooja Sharma\nAddress: 19 Lake Road, Pune\nPIN Code: 411001")

    result = extraction.extract(data, document_type="bank_passbook")

    assert result["type"] == "bank_passbook"
    assert result["type_source"] == "user_assertion"
    assert "applicant_name" not in result["fields"]
    assert result["fields"]["holder_name"]["value"] == "Pooja Sharma"
    assert result["fields"]["document_address"]["value"] == "19 Lake Road, Pune"
    assert result["fields"]["pin"]["value"] == "411001"


def test_spouse_passport_holder_name_is_scoped_to_spouse() -> None:
    result = extraction.extract(
        _pdf(
            "Passport\nName: Kiran Rao\nDate of Birth: 2001-06-07\n"
            "Father's Name: Mahesh Rao\nPresent Address: 8 River Road"
        ),
        document_type="spouse_passport",
    )

    assert "applicant_name" not in result["fields"]
    assert result["fields"]["spouse_name"]["value"] == "Kiran Rao"
    assert result["fields"]["holder_date_of_birth"]["value"] == "2001-06-07"
    assert "date_of_birth" not in result["fields"]
    assert result["fields"]["document_address"]["value"] == "8 River Road"
    assert "holder_father_name" not in result["fields"]
    assert "father_name" not in result["fields"]
    assert "present_address" not in result["fields"]


def test_supported_catalog_types_accept_common_aliases() -> None:
    expected = {
        "PAN": "pan",
        "government service record": "government_service_record",
        "driving license": "driving_licence",
        "voter id": "voter_id",
        "life insurance policy": "life_insurance_policy",
        "water bill": "water_bill",
        "telephone bill": "telephone_bill",
        "electricity bill": "electricity_bill",
        "tax assessment order": "tax_assessment_order",
        "gas connection": "gas_connection",
        "employer address certificate": "employer_address_certificate",
        "spouse passport": "spouse_passport",
        "Tatkaal scheme undertaking": "tatkaal_undertaking",
        "Tatkal undertaking": "tatkaal_undertaking",
        "rental agreement": "rent_agreement",
        "bank passbook": "bank_passbook",
        "Aadhaar Card": "aadhaar",
        "EPIC": "voter_id",
    }
    for supplied, canonical in expected.items():
        assert extraction._normalize_document_type(supplied) == canonical


def test_image_bytes_report_local_ocr_unavailable_explicitly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        extraction,
        "_create_ocr_engine",
        lambda: (None, "OCR unavailable: local runtime is not installed."),
    )

    result = extraction.extract(_png(), document_type="application")

    assert result["status"] == "partial"
    assert result["fields"] == {}
    assert any("OCR unavailable" in warning for warning in result["warnings"])
    assert result["pages"][0]["method"] == "unreadable"


def test_ocr_retries_initialization_failure_and_reuses_the_loaded_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    starts = 0
    engine = object()

    def initialize():
        nonlocal starts
        starts += 1
        if starts == 1:
            raise RuntimeError("temporary startup failure")
        return engine

    monkeypatch.setitem(sys.modules, "rapidocr_onnxruntime", SimpleNamespace(RapidOCR=initialize))
    extraction._load_ocr_engine.cache_clear()
    try:
        assert extraction._create_ocr_engine()[0] is None
        assert extraction._create_ocr_engine() == (engine, None)
        assert extraction._create_ocr_engine() == (engine, None)
        assert starts == 2
    finally:
        extraction._load_ocr_engine.cache_clear()


def test_image_ocr_fields_keep_ocr_provenance(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(extraction, "_create_ocr_engine", lambda: (object(), None))
    monkeypatch.setattr(
        extraction,
        "_run_ocr",
        lambda _image, _engine: [
            ("Applicant Name: Riya Nair", 0.91),
            ("Date of Birth: 14/05/2001", 0.88),
        ],
    )

    result = extraction.extract(_png(), document_type="application")

    assert result["fields"]["applicant_name"]["value"] == "Riya Nair"
    assert result["fields"]["applicant_name"]["method"] == "ocr"
    assert result["fields"]["date_of_birth"]["value"] == "2001-05-14"


def test_ocr_joined_labels_preserve_raw_text_and_hold_unspaced_name_for_review(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(extraction, "_create_ocr_engine", lambda: (object(), None))
    monkeypatch.setattr(
        extraction,
        "_run_ocr",
        lambda _image, _engine: [
            ("ApplicantName:SYNTHETICPERSON0024", 0.89),
            ("Dateof Birth:1998-04-17", 0.86),
            ("Application Type:Fresh", 0.90),
            ("Scheme:Normal", 0.87),
        ],
    )

    result = extraction.extract(_png(), document_type="application")

    name = result["fields"]["applicant_name"]
    assert result["status"] == "needs_review"
    assert name["value"] is None
    assert name["raw"] == "SYNTHETICPERSON0024"
    assert name["candidates"] == ["SYNTHETICPERSON0024"]
    assert name["ambiguous"] is True
    assert name["source_label"] == "ApplicantName"
    assert name["method"] == "ocr"
    assert result["fields"]["date_of_birth"]["value"] == "1998-04-17"
    assert result["fields"]["date_of_birth"]["raw"] == "1998-04-17"
    assert result["fields"]["date_of_birth"]["source_label"] == "Dateof Birth"
    assert any(
        "Ambiguous OCR applicant-name reading 'SYNTHETICPERSON0024'" in warning
        and "no name spacing was inferred" in warning
        for warning in result["warnings"]
    )


def test_ocr_applicant_name_with_digits_is_never_auto_confirmed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(extraction, "_create_ocr_engine", lambda: (object(), None))
    monkeypatch.setattr(
        extraction,
        "_run_ocr",
        lambda _image, _engine: [
            ("Applicant Name: SYNTHETIC PERSON O320", 0.89),
            ("Date of Birth: 2012-06-15", 0.91),
        ],
    )

    result = extraction.extract(_png(), document_type="application")

    name = result["fields"]["applicant_name"]
    assert result["status"] == "needs_review"
    assert name["ambiguous"] is True
    assert name["value"] is None
    assert name["raw"] == "SYNTHETIC PERSON O320"
    assert name["candidates"] == ["SYNTHETIC PERSON O320"]
    assert any("contains digits" in warning for warning in result["warnings"])


def test_joined_label_tolerance_is_ocr_only_and_respects_following_labels() -> None:
    native_fields, _warnings = extraction._extract_fields(
        [
            extraction._TextLine("ApplicantName:SYNTHETICPERSON0024", 1, "native_text", 0.94),
            extraction._TextLine("Dateof Birth: 1998-04-17", 1, "native_text", 0.94),
        ],
        "application",
    )
    assert native_fields == {}

    ocr_fields, _warnings = extraction._extract_fields(
        [
            extraction._TextLine("ApplicantName", 1, "ocr", 0.68),
            extraction._TextLine("Dateof Birth: 1998-04-17", 1, "ocr", 0.68),
        ],
        "application",
    )
    assert "applicant_name" not in ocr_fields
    assert ocr_fields["date_of_birth"]["value"] == "1998-04-17"


def test_scanned_pdf_uses_bounded_local_ocr_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(extraction, "_create_ocr_engine", lambda: (object(), None))
    monkeypatch.setattr(
        extraction,
        "_run_ocr",
        lambda _image, _engine: [
            ("Passport Application Form", 0.96),
            ("Applicant Name: Asha Rao", 0.92),
        ],
    )

    result = extraction.extract(_pdf(""), document_type="application")

    assert result["fields"]["applicant_name"]["value"] == "Asha Rao"
    assert result["fields"]["applicant_name"]["method"] == "ocr"
    assert result["pages"][0]["method"] == "ocr"
    assert result["pages"][0]["ocr_attempted"] is True


def test_invalid_and_oversized_uploads_fail_clearly(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(extraction.ExtractionError, match="valid PDF or supported image"):
        extraction.extract(b"not a document")

    monkeypatch.setattr(extraction, "MAX_UPLOAD_BYTES", 8)
    with pytest.raises(extraction.ExtractionError, match="20 MiB processing limit"):
        extraction.extract(b"0123456789")


def test_password_protected_pdf_is_rejected() -> None:
    fitz = pytest.importorskip("fitz")
    try:
        data = _pdf(
            "Applicant Name: Asha Rao",
            encryption=fitz.PDF_ENCRYPT_AES_256,
            user_pw="secret",
            owner_pw="owner",
        )
    except (TypeError, ValueError):
        pytest.skip("Installed PyMuPDF cannot create an encrypted fixture.")

    with pytest.raises(extraction.ExtractionError, match="Password-protected"):
        extraction.extract(data, document_type="application")


def test_pdf_page_limit_is_enforced(monkeypatch: pytest.MonkeyPatch) -> None:
    data = _pdf("Passport Application Form", pages=2)
    monkeypatch.setattr(extraction, "MAX_PDF_PAGES", 1)

    with pytest.raises(extraction.ExtractionError, match="1-page processing limit"):
        extraction.extract(data)


def test_image_dimension_limit_is_enforced_before_ocr_initialization(monkeypatch: pytest.MonkeyPatch) -> None:
    data = _png(width=extraction.MAX_IMAGE_EDGE + 1, height=1)

    def unexpected_ocr_initialization():
        pytest.fail("Rejected image dimensions must not initialize the OCR engine.")

    monkeypatch.setattr(extraction, "_create_ocr_engine", unexpected_ocr_initialization)

    with pytest.raises(extraction.ExtractionError, match="edge limit"):
        extraction.extract(data, document_type="application")


def test_objection_notice_infers_type_and_retains_only_code_field():
    result = extraction.extract(_pdf(
        "Passport Objection Notice\nObjection Code: OBJ-05\nApplicant Name: Riya Example\nFile Number: PUNE/123456"
    ))

    assert result["type"] == "objection_notice"
    assert result["fields"]["objection_code"]["value"] == "OBJ05"
    assert set(result["fields"]) == {"objection_code"}
    assert "Riya Example" not in repr(result)
    assert "PUNE/123456" not in repr(result)


def test_objection_notice_with_multiple_codes_requires_manual_review():
    result = extraction.extract(_pdf("Objection Notice\nCode: OBJ05\nRelated code: OBJ12"))

    assert result["fields"]["objection_code"]["value"] is None
    assert result["fields"]["objection_code"]["ambiguous"] is True
    assert set(result["fields"]["objection_code"]["candidates"]) == {"OBJ05", "OBJ12"}


def test_scanned_objection_notice_ocr_keeps_only_code(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(extraction, "_create_ocr_engine", lambda: (object(), None))
    monkeypatch.setattr(extraction, "_run_ocr", lambda _image, _engine: [
        ("Passport Objection Notice", 0.96), ("Objection Code: OBJ05", 0.91),
        ("Applicant Name: Riya Example", 0.92), ("File Number: EXAMPLE/123456", 0.89),
    ])

    result = extraction.extract(_pdf(""))

    assert result["type"] == "objection_notice"
    assert result["fields"]["objection_code"]["value"] == "OBJ05"
    assert set(result["fields"]) == {"objection_code"}
    assert "Riya Example" not in repr(result)
    assert "EXAMPLE/123456" not in repr(result)

