"""Bounded, local-only extraction for passport preparation documents.

The module deliberately uses only labelled text. It does not guess missing
values from context, persist uploaded bytes, or send documents to a service.
PyMuPDF is required for PDFs; RapidOCR is an optional local OCR dependency.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from functools import cache
from io import BytesIO
import re
from threading import Lock
import warnings as python_warnings
from typing import Any, Iterable


MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_PDF_PAGES = 40
MAX_IMAGE_FRAMES = 4
MAX_IMAGE_PIXELS = 20_000_000
MAX_IMAGE_EDGE = 5_000
MAX_RENDER_EDGE = 2_200
MAX_PAGE_TEXT_CHARS = 80_000
MAX_TOTAL_TEXT_CHARS = 500_000
MAX_EXTRACTED_LINES = 8_000
MAX_RAW_FIELD_CHARS = 1_000
_TEXT_THRESHOLD = 28
_OCR_START = Lock()
_OCR_INFERENCE = Lock()

DOCUMENT_TYPES = frozenset(
    {
        "application",
        "receipt",
        "birth_certificate",
        "matriculation_certificate",
        "diploma_pass_certificate",
        "nursing_certificate",
        "professional_degree_certificate",
        "immigration_visa",
        "permanent_resident_card",
        "passport_pages_travel_history",
        "overseas_travel_statement",
        "continuous_discharge_certificate",
        "aadhaar",
        "old_passport",
        "pan",
        "government_service_record",
        "driving_licence",
        "voter_id",
        "life_insurance_policy",
        "water_bill",
        "telephone_bill",
        "electricity_bill",
        "tax_assessment_order",
        "gas_connection",
        "employer_address_certificate",
        "spouse_passport",
        "tatkaal_undertaking",
        "rent_agreement",
        "bank_passbook",
        "annexure_a",
        "annexure_c",
        "annexure_d",
        "adoption_deed",
        "adoption_declaration",
        "annexure_g",
        "annexure_h",
        "objection_notice",
        "parent_passport",
        "marriage_certificate",
        "student_photo_id",
        "ration_card",
        "community_certificate",
        "arms_licence",
        "pension_document",
        "service_photo_id",
        "short_validity_cause_evidence",
        "other",
    }
)


class ExtractionError(ValueError):
    """Raised when an upload cannot be safely opened or processed."""


@dataclass(frozen=True)
class _TextLine:
    text: str
    page: int
    method: str
    confidence: float


@dataclass(frozen=True)
class _PageText:
    number: int
    text: str
    method: str
    ocr_attempted: bool = False
    ocr_text: str = ""


_FIELD_LABELS: dict[str, tuple[str, ...]] = {
    "applicant_name": (
        r"applicant(?:['’]s)?\s+(?:full\s+)?name",
        r"name\s+of\s+(?:the\s+)?applicant",
        r"full\s+name\s+of\s+(?:the\s+)?applicant",
    ),
    "given_name": (r"given\s+name", r"first\s+name"),
    "date_of_birth": (r"date\s+of\s+birth", r"birth\s+date", r"dob"),
    "father_name": (
        r"father(?:['’]s)?\s+name",
        r"name\s+of\s+(?:the\s+)?father",
    ),
    "mother_name": (
        r"mother(?:['’]s)?\s+name",
        r"name\s+of\s+(?:the\s+)?mother",
    ),
    "spouse_name": (
        r"spouse(?:['’]s)?\s+name",
        r"name\s+of\s+(?:the\s+)?spouse",
        r"husband(?:['’]s)?\s+name",
        r"wife(?:['’]s)?\s+name",
    ),
    "present_address": (
        r"present\s+(?:residential\s+)?address",
        r"current\s+address",
        r"residential\s+address",
    ),
    "pin": (r"pin(?:\s*code)?", r"postal\s+code", r"pincode"),
    "application_type": (
        r"type\s+of\s+application",
        r"application\s+type",
        r"fresh\s*/\s*reissue",
    ),
    "scheme": (
        r"application\s+scheme",
        r"passport\s+scheme",
        r"scheme",
    ),
    "appointment_date": (
        r"appointment\s+date(?:\s*(?:and|&)\s*time)?",
        r"date\s+of\s+appointment",
    ),
    "appointment_location": (
        r"appointment\s+(?:centre|center|location|office)",
        r"passport\s+seva\s+kendra",
        r"psk\s+(?:name|location)",
    ),
    "reissue_reason": (
        r"reason\s+for\s+reissue",
        r"reissue\s+reason",
        r"reason\s+for\s+(?:issue|issuance)\s+of\s+passport",
    ),
    "place_of_birth": (r"place\s+of\s+birth", r"birthplace"),
    "employment_type": (
        r"employment\s+(?:type|status)",
        r"type\s+of\s+employment",
    ),
    "holder_name": (
        r"account\s+holder(?:'s)?\s+name",
        r"name\s+of\s+(?:the\s+)?account\s+holder",
        r"name\s+on\s+(?:the\s+)?account",
        r"consumer(?:'s)?\s+name",
        r"customer(?:'s)?\s+name",
        r"policy\s+holder(?:'s)?\s+name",
        r"name\s+of\s+(?:the\s+)?insured",
        r"insured(?:'s)?\s+name",
        r"name\s+of\s+(?:the\s+)?life\s+assured",
        r"life\s+assured(?:'s)?\s+name",
        r"proposer(?:'s)?\s+name",
        r"name\s+of\s+(?:the\s+)?proposer",
        r"employee(?:'s)?\s+name",
        r"name\s+of\s+(?:the\s+)?employee",
        r"tenant(?:'s)?\s+name",
        r"name\s+of\s+(?:the\s+)?tenant",
        r"assessee(?:'s)?\s+name",
        r"name\s+of\s+(?:the\s+)?assessee",
        r"card\s+holder(?:'s)?\s+name",
        r"name\s+on\s+(?:the\s+)?card",
        r"name\s+of\s+voter",
        r"name\s+of\s+consumer",
    ),
    "document_address": (
        r"service\s+address",
        r"customer\s+address",
        r"property\s+address",
        r"premises\s+address",
        r"registered\s+address",
        r"tenant\s+address",
        r"address\s+of\s+(?:the\s+)?property",
        r"address",
    ),
}

_FIELD_LABEL_PATTERNS = {
    field: re.compile(r"(?:" + "|".join(patterns) + r")", re.IGNORECASE)
    for field, patterns in _FIELD_LABELS.items()
}

# OCR occasionally merges the words in common labels. Keep these variants
# narrowly scoped to OCR lines so native text remains an exact-label parser.
_OCR_JOINED_LABEL_PATTERNS: dict[str, tuple[re.Pattern[str], ...]] = {
    "applicant_name": (re.compile(r"applicant(?:['’]s)?name", re.IGNORECASE),),
    "date_of_birth": (re.compile(r"date\s*of\s*birth", re.IGNORECASE),),
}

_HOLDER_DOCUMENT_TYPES = frozenset(
    {
        "pan",
        "government_service_record",
        "driving_licence",
        "voter_id",
        "life_insurance_policy",
        "water_bill",
        "telephone_bill",
        "electricity_bill",
        "tax_assessment_order",
        "gas_connection",
        "employer_address_certificate",
        "rent_agreement",
        "bank_passbook",
        "parent_passport",
    }
)

_DATE_PATTERNS = (
    # Year-first dates are unambiguous with ISO or common numeric separators.
    re.compile(r"(?<!\d)(\d{4})[./-](\d{1,2})[./-](\d{1,2})(?!\d)"),
    # Numeric dates are interpreted only when their order is unambiguous.
    re.compile(r"(?<!\d)(\d{1,2})[./-](\d{1,2})[./-](\d{4})(?!\d)"),
)


def extract(data: bytes, document_type: str | None = None) -> dict[str, Any]:
    """Extract conservative labelled fields from PDF or raster image bytes.

    ``document_type`` is an optional user assertion. It wins over content
    inference but is identified as such in the result and checked for conflict.
    Uploaded bytes are held only for the duration of this call.
    """

    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise ExtractionError("Upload must be provided as bytes.")
    size = data.nbytes if isinstance(data, memoryview) else len(data)
    if size == 0:
        raise ExtractionError("The uploaded file is empty.")
    if size > MAX_UPLOAD_BYTES:
        raise ExtractionError("Upload exceeds the 20 MiB processing limit.")
    blob = data.tobytes() if isinstance(data, memoryview) else bytes(data)

    asserted_type = _normalize_document_type(document_type) if document_type is not None else None
    pages: list[_PageText]
    page_metadata: list[dict[str, Any]]
    warnings: list[str] = []

    pdf_header = blob[:1024].find(b"%PDF-") >= 0
    if pdf_header:
        pages, page_metadata, source_warnings = _extract_pdf_pages(blob)
    else:
        pages, page_metadata, source_warnings = _extract_image_pages(blob)
    warnings.extend(source_warnings)

    combined_text = "\n".join(page.text for page in pages)
    reference_material = _looks_like_public_reference_material(combined_text)
    inferred_type = "other" if reference_material else _infer_document_type(combined_text)
    is_tatkaal_undertaking = inferred_type == "tatkaal_undertaking"
    final_type = asserted_type or inferred_type
    type_source = "user_assertion" if asserted_type else "content_inferred"
    if reference_material:
        warnings.append(
            "This looks like a government instruction, service, or rule document rather than "
            "a personal record. No applicant fields were extracted; upload your own document."
        )
    elif is_tatkaal_undertaking:
        warnings.append(
            "This is a Tatkaal undertaking form. Its printed document list is not evidence from "
            "your own records; review any completed selections manually. No applicant fields were extracted."
        )
    if asserted_type and inferred_type != "other" and asserted_type != inferred_type:
        warnings.append(
            f"The supplied document type '{asserted_type}' is a user assertion; "
            f"the extracted text suggests '{inferred_type}'. Review the type."
        )
    elif inferred_type == "other" and asserted_type is None:
        warnings.append("Document type could not be inferred confidently; review it.")

    lines, lines_truncated = _make_lines(pages)
    if lines_truncated:
        warnings.append(f"Field scanning stopped at the {MAX_EXTRACTED_LINES}-line processing limit.")
    if reference_material or is_tatkaal_undertaking:
        fields = {}
    else:
        fields, field_warnings = _extract_fields(lines, final_type)
        warnings.extend(field_warnings)

    readable = any(page.text.strip() for page in pages)
    if any(
        marker in warning
        for warning in warnings
        for marker in (
            "OCR unavailable",
            "OCR failed",
            "OCR found no readable text",
            "stopped at the total character limit",
            "truncated at the total character limit",
            "truncated at the per-page character limit",
            "Field scanning stopped at",
        )
    ):
        status = "partial"
    elif not readable:
        status = "unreadable"
    elif any(
        "ambiguous" in warning.lower()
        or "conflict" in warning.lower()
        or "review the type" in warning.lower()
        or "document type could not be inferred" in warning.lower()
        for warning in warnings
    ):
        status = "needs_review"
    elif not fields:
        status = "needs_review"
    else:
        status = "complete"

    return {
        "type": final_type,
        "type_source": type_source,
        "document_type_assertion": asserted_type,
        "status": status,
        "fields": fields,
        "warnings": _dedupe(warnings),
        "pages": page_metadata,
    }


def _normalize_document_type(value: str) -> str:
    if not isinstance(value, str):
        raise ExtractionError("document_type must be a supported type name.")
    normalized = re.sub(r"[\s-]+", "_", value.strip().casefold())
    aliases = {
        "application_form": "application",
        "passport_application": "application",
        "passport_application_form": "application",
        "appointment_receipt": "receipt",
        "payment_receipt": "receipt",
        "objection_letter": "objection_notice",
        "objection_memo": "objection_notice",
        "passport_objection": "objection_notice",
        "birthcertificate": "birth_certificate",
        "school_certificate": "matriculation_certificate",
        "matriculation": "matriculation_certificate",
        "diploma": "diploma_pass_certificate",
        "polytechnic_diploma": "diploma_pass_certificate",
        "nursing_certificate": "nursing_certificate",
        "professional_degree": "professional_degree_certificate",
        "permanent_immigration_visa": "immigration_visa",
        "permanent_resident_card": "permanent_resident_card",
        "travel_history_statement": "overseas_travel_statement",
        "cdc": "continuous_discharge_certificate",
        "aadhaar_card": "aadhaar",
        "aadhar": "aadhaar",
        "aadhar_card": "aadhaar",
        "passport": "old_passport",
        "oldpassport": "old_passport",
        "driving_license": "driving_licence",
        "drivers_license": "driving_licence",
        "driving_license_card": "driving_licence",
        "driver_license": "driving_licence",
        "government_service": "government_service_record",
        "service_record": "government_service_record",
        "voter_card": "voter_id",
        "voter_identity_card": "voter_id",
        "epic": "voter_id",
        "life_policy": "life_insurance_policy",
        "phone_bill": "telephone_bill",
        "telephone_connection": "telephone_bill",
        "electricity_connection": "electricity_bill",
        "property_tax_assessment": "tax_assessment_order",
        "gas_bill": "gas_connection",
        "employer_certificate": "employer_address_certificate",
        "spouse_passport": "spouse_passport",
        "tatkaal_undertaking_form": "tatkaal_undertaking",
        "tatkaal_scheme_undertaking": "tatkaal_undertaking",
        "tatkal_undertaking": "tatkaal_undertaking",
        "parent_passports": "parent_passport",
        "parent_passport_copy": "parent_passport",
        "rental_agreement": "rent_agreement",
        "bank_statement_passbook": "bank_passbook",
    }
    normalized = aliases.get(normalized, normalized)
    if normalized not in DOCUMENT_TYPES:
        raise ExtractionError(
            "Unsupported document_type. Use application, receipt, birth_certificate, "
            "matriculation_certificate, diploma_pass_certificate, nursing_certificate, professional_degree_certificate, "
            "immigration_visa, permanent_resident_card, passport_pages_travel_history, overseas_travel_statement, "
            "continuous_discharge_certificate, aadhaar, old_passport, pan, government_service_record, "
            "driving_licence, voter_id, life_insurance_policy, water_bill, telephone_bill, "
            "electricity_bill, tax_assessment_order, gas_connection, employer_address_certificate, "
            "spouse_passport, tatkaal_undertaking, parent_passport, marriage_certificate, annexure_c, annexure_d, adoption_deed, adoption_declaration, objection_notice, rent_agreement, bank_passbook, or other."
        )
    return normalized


def _extract_pdf_pages(data: bytes) -> tuple[list[_PageText], list[dict[str, Any]], list[str]]:
    try:
        import fitz  # PyMuPDF
    except ImportError as exc:
        raise ExtractionError("PDF extraction requires PyMuPDF (install the PyMuPDF package).") from exc

    try:
        document = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise ExtractionError("The PDF is invalid or unreadable.") from exc

    pages: list[_PageText] = []
    metadata: list[dict[str, Any]] = []
    result_warnings: list[str] = []
    try:
        if getattr(document, "needs_pass", False):
            raise ExtractionError("Password-protected PDFs are not supported.")
        if document.page_count < 1:
            raise ExtractionError("The PDF contains no pages.")
        if document.page_count > MAX_PDF_PAGES:
            raise ExtractionError(f"PDF exceeds the {MAX_PDF_PAGES}-page processing limit.")

        total_chars = 0
        engine: Any | None = None
        engine_checked = False
        for page_index in range(document.page_count):
            page_number = page_index + 1
            try:
                page = document.load_page(page_index)
                native = page.get_text("text") or ""
            except Exception as exc:
                raise ExtractionError(f"PDF page {page_number} could not be read.") from exc
            native = _limit_text(native, MAX_PAGE_TEXT_CHARS, result_warnings)
            method = "native_text"
            text = native
            ocr_text = ""
            recognized: list[tuple[str, float]] = []
            should_ocr = _text_signal_count(native) < _TEXT_THRESHOLD
            if should_ocr:
                if not engine_checked:
                    engine, issue = _create_ocr_engine()
                    engine_checked = True
                    if issue:
                        result_warnings.append(issue)
                if engine is not None:
                    try:
                        pixmap = _render_pdf_page(page, fitz)
                        from PIL import Image

                        image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
                        recognized = _run_ocr(image, engine)
                        ocr_text = "\n".join(line for line, _ in recognized if line.strip())
                        if ocr_text.strip():
                            text = f"{native.rstrip()}\n{ocr_text}" if native.strip() else ocr_text
                            method = "mixed" if native.strip() else "ocr"
                        else:
                            result_warnings.append(f"OCR found no readable text on PDF page {page_number}.")
                    except Exception as exc:
                        result_warnings.append(
                            f"OCR failed on PDF page {page_number} ({type(exc).__name__}); review the scan."
                        )
            text = _limit_text(text, MAX_PAGE_TEXT_CHARS, result_warnings)
            remaining = MAX_TOTAL_TEXT_CHARS - total_chars
            if remaining <= 0:
                result_warnings.append("Text extraction stopped at the total character limit.")
                break
            if len(text) > remaining:
                text = text[:remaining]
                result_warnings.append("Text extraction was truncated at the total character limit.")
            total_chars += len(text)
            pages.append(_PageText(page_number, text, method, should_ocr, ocr_text))
            metadata.append(
                {
                    "page": page_number,
                    "method": method,
                    "characters": len(text),
                    "ocr_attempted": should_ocr,
                }
            )
    finally:
        document.close()
    return pages, metadata, result_warnings


def _render_pdf_page(page: Any, fitz: Any) -> Any:
    rect = page.rect
    longest = max(float(rect.width), float(rect.height), 1.0)
    scale = min(1.5, MAX_RENDER_EDGE / longest)
    pixmap = page.get_pixmap(
        matrix=fitz.Matrix(scale, scale),
        colorspace=fitz.csRGB,
        alpha=False,
    )
    if pixmap.width > MAX_RENDER_EDGE or pixmap.height > MAX_RENDER_EDGE:
        raise ExtractionError("Rendered PDF page exceeded the image processing limit.")
    return pixmap


def _extract_image_pages(data: bytes) -> tuple[list[_PageText], list[dict[str, Any]], list[str]]:
    try:
        from PIL import Image, ImageOps
    except ImportError as exc:
        raise ExtractionError("Image extraction requires Pillow.") from exc

    try:
        image_file = Image.open(BytesIO(data))
    except Exception as exc:
        raise ExtractionError("Upload must be a valid PDF or supported image file.") from exc

    allowed_formats = {"PNG", "JPEG", "TIFF", "WEBP", "BMP"}
    image_format = (image_file.format or "").upper()
    if image_format not in allowed_formats:
        image_file.close()
        raise ExtractionError("Unsupported image format; use PNG, JPEG, TIFF, WEBP, or BMP.")
    frame_count = int(getattr(image_file, "n_frames", 1))
    if frame_count > MAX_IMAGE_FRAMES:
        image_file.close()
        raise ExtractionError(f"Image contains more than {MAX_IMAGE_FRAMES} frames/pages.")

    pages: list[_PageText] = []
    metadata: list[dict[str, Any]] = []
    result_warnings: list[str] = []
    engine: Any | None = None
    engine_checked = False
    total_chars = 0
    try:
        for frame in range(frame_count):
            image_file.seek(frame)
            width, height = image_file.size
            if width < 1 or height < 1 or width > MAX_IMAGE_EDGE or height > MAX_IMAGE_EDGE:
                raise ExtractionError(
                    f"Image dimensions exceed the {MAX_IMAGE_EDGE}-pixel edge limit."
                )
            if width * height > MAX_IMAGE_PIXELS:
                raise ExtractionError("Image exceeds the 20-megapixel processing limit.")
            try:
                with python_warnings.catch_warnings():
                    python_warnings.simplefilter("error", Image.DecompressionBombWarning)
                    image_file.load()
                image = ImageOps.exif_transpose(image_file).convert("RGB")
                image.thumbnail((MAX_RENDER_EDGE, MAX_RENDER_EDGE), Image.Resampling.LANCZOS)
            except Image.DecompressionBombError as exc:
                raise ExtractionError("Image exceeds the safe decompression limit.") from exc
            except Image.DecompressionBombWarning as exc:
                raise ExtractionError("Image exceeds the safe decompression limit.") from exc
            except Exception as exc:
                raise ExtractionError(f"Image page {frame + 1} could not be decoded.") from exc

            # Validate and safely decode the image before loading the optional
            # OCR runtime. A rejected or unreadable upload should fail fast and
            # must not pay the cold model-initialization cost.
            if not engine_checked:
                engine, issue = _create_ocr_engine()
                engine_checked = True
                if issue:
                    result_warnings.append(issue)

            text = ""
            method = "unreadable"
            recognized: list[tuple[str, float]] = []
            if engine is not None:
                try:
                    recognized = _run_ocr(image, engine)
                    text = "\n".join(line for line, _ in recognized if line.strip())
                    if text.strip():
                        method = "ocr"
                    else:
                        result_warnings.append(f"OCR found no readable text on image page {frame + 1}.")
                except Exception as exc:
                    result_warnings.append(
                        f"OCR failed on image page {frame + 1} ({type(exc).__name__}); review the scan."
                    )
            text = _limit_text(text, MAX_PAGE_TEXT_CHARS, result_warnings)
            remaining = MAX_TOTAL_TEXT_CHARS - total_chars
            if remaining <= 0:
                result_warnings.append("Text extraction stopped at the total character limit.")
                break
            if len(text) > remaining:
                text = text[:remaining]
                result_warnings.append("Text extraction was truncated at the total character limit.")
            total_chars += len(text)
            page_number = frame + 1
            pages.append(_PageText(page_number, text, method, True, text if method == "ocr" else ""))
            metadata.append(
                {
                    "page": page_number,
                    "method": method,
                    "characters": len(text),
                    "ocr_attempted": engine is not None,
                }
            )
    finally:
        image_file.close()
    return pages, metadata, result_warnings


def _create_ocr_engine() -> tuple[Any | None, str | None]:
    try:
        with _OCR_START:
            return _load_ocr_engine(), None
    except ImportError:
        return None, "OCR unavailable: install the optional rapidocr-onnxruntime package for local scan reading."
    except Exception as exc:
        return None, f"OCR unavailable: local engine could not start ({type(exc).__name__})."


@cache
def _load_ocr_engine() -> Any:
    """Keep the optional local OCR model in memory after successful initialization."""

    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def _run_ocr(image: Any, engine: Any) -> list[tuple[str, float]]:
    """Run the configured RapidOCR engine and normalize its common output form."""

    import numpy as np

    pixels = np.asarray(image.convert("RGB"))
    with _OCR_INFERENCE:
        result = engine(pixels)
    if isinstance(result, tuple):
        result = result[0]
    if not result:
        return []
    lines: list[tuple[str, float]] = []
    for item in result:
        if isinstance(item, dict):
            value = item.get("text", "")
            score = item.get("score", 0.65)
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            value = item[1]
            score = item[2] if len(item) >= 3 else 0.65
        else:
            continue
        text = str(value).strip()
        if not text:
            continue
        try:
            confidence = float(score)
        except (TypeError, ValueError):
            confidence = 0.65
        lines.append((text, min(1.0, max(0.0, confidence))))
    return lines


def _make_lines(pages: Iterable[_PageText]) -> tuple[list[_TextLine], bool]:
    lines: list[_TextLine] = []
    for page in pages:
        if page.method == "mixed" and page.ocr_text:
            native_text = page.text.removesuffix("\n" + page.ocr_text)
            sources = ((native_text, "native_text", 0.94), (page.ocr_text, "ocr", 0.68))
        else:
            method = "ocr" if page.method == "ocr" else "native_text"
            confidence = 0.68 if method == "ocr" else 0.94
            sources = ((page.text, method, confidence),)
        for source_text, method, confidence in sources:
            for raw_line in source_text.splitlines():
                text = raw_line.strip()
                if text:
                    if len(lines) >= MAX_EXTRACTED_LINES:
                        return lines, True
                    lines.append(_TextLine(text, page.number, method, confidence))
    return lines, False


def _extract_fields(
    lines: list[_TextLine], document_type: str
) -> tuple[dict[str, dict[str, Any]], list[str]]:
    found: dict[str, list[dict[str, Any]]] = {}
    result_warnings: list[str] = []
    for index, line in enumerate(lines):
        if document_type == "objection_notice":
            # Keep only a printed code from an objection notice; unrelated
            # names and identifiers in the letter are intentionally ignored.
            for match in re.finditer(r"\bOBJ\s*[-:#]?\s*(\d{2})\b", line.text, re.IGNORECASE):
                found.setdefault("objection_code", []).append(
                    _field_candidate("objection_code", f"OBJ{match.group(1)}", line, "Objection code")
                )
            continue
        for field, pattern in _FIELD_LABEL_PATTERNS.items():
            match = _match_label_prefix(line.text, pattern)
            if not match and line.method == "ocr":
                match = _match_ocr_label_prefix(line.text, field)
            if not match:
                continue
            raw_value, source_label = match
            if not raw_value:
                raw_value = _following_value(lines, index, field)
            if raw_value:
                target_field = field
                holder_scoped_document = (
                    document_type == "spouse_passport" or document_type in _HOLDER_DOCUMENT_TYPES
                )
                if holder_scoped_document and field in {"father_name", "mother_name", "spouse_name"}:
                    # The current schema has no holder-relative-name fields;
                    # do not mislabel another person's relations as the applicant's.
                    continue
                if field == "date_of_birth" and holder_scoped_document:
                    target_field = "holder_date_of_birth"
                elif field == "present_address" and holder_scoped_document:
                    target_field = "document_address"
                elif field == "document_address" and document_type in {"application", "receipt"}:
                    target_field = "present_address"
                found.setdefault(target_field, []).append(
                    _field_candidate(target_field, raw_value, line, source_label)
                )

        # A bare "Name" is only meaningful on document types where it normally
        # names the document holder/child. Avoid interpreting arbitrary names.
        if document_type == "spouse_passport":
            generic = _match_generic_name(line.text)
            if generic:
                raw_value, source_label = generic
                if not raw_value:
                    raw_value = _following_value(lines, index, "spouse_name")
                if raw_value:
                    found.setdefault("spouse_name", []).append(
                        _field_candidate("spouse_name", raw_value, line, source_label)
                    )
        elif document_type in _HOLDER_DOCUMENT_TYPES:
            generic = _match_generic_name(line.text)
            if generic:
                raw_value, source_label = generic
                if not raw_value:
                    raw_value = _following_value(lines, index, "holder_name")
                if raw_value:
                    found.setdefault("holder_name", []).append(
                        _field_candidate("holder_name", raw_value, line, source_label)
                    )
        elif document_type in {
            "application",
            "receipt",
            "birth_certificate",
            "matriculation_certificate",
            "aadhaar",
            "old_passport",
        }:
            generic = _match_generic_name(line.text)
            if generic:
                raw_value, source_label = generic
                if not raw_value:
                    raw_value = _following_value(lines, index, "applicant_name")
                if raw_value:
                    found.setdefault("applicant_name", []).append(
                        _field_candidate("applicant_name", raw_value, line, source_label)
                    )

    fields: dict[str, dict[str, Any]] = {}
    for field, candidates in found.items():
        for candidate in candidates:
            note = candidate.get("date_note") or candidate.get("validation_note")
            if note:
                result_warnings.append(f"{field.replace('_', ' ').capitalize()}: {note}")
        normalized: dict[str, list[dict[str, Any]]] = {}
        for candidate in candidates:
            value = candidate["value"]
            key = value.casefold() if isinstance(value, str) else repr(value)
            if candidate.get("ambiguous"):
                key = f"ambiguous:{candidate.get('raw')}"
            normalized.setdefault(key, []).append(candidate)
        if len(normalized) == 1:
            fields[field] = candidates[0]
            continue
        primary = dict(candidates[0])
        primary["value"] = None
        primary["ambiguous"] = True
        primary["candidates"] = _dedupe(
            [candidate["value"] for candidate in candidates if candidate["value"] is not None]
        )
        primary["raw_values"] = _dedupe([candidate["raw"] for candidate in candidates])
        fields[field] = primary
        result_warnings.append(f"Ambiguous {field.replace('_', ' ')}: multiple labelled values disagree.")

    for field, value in fields.items():
        if value.get("ambiguous") and not any(field.replace("_", " ") in w for w in result_warnings):
            result_warnings.append(f"Ambiguous {field.replace('_', ' ')}; review the source text.")
    return fields, result_warnings


def _match_label_prefix(text: str, label_pattern: re.Pattern[str]) -> tuple[str, str] | None:
    match = re.match(
        r"^\s*(?:\d+\s*[.)]\s*)?(.+?)\s*(?::|：|[-–—]\s*|\s{2,}|$)(.*)$",
        text,
    )
    # A broad split is used only after verifying the leading text against the
    # field's anchored label expression.
    if not match:
        return None
    prefix = match.group(1).strip()
    if not label_pattern.fullmatch(prefix):
        return None
    value = match.group(2).strip()
    value = _truncate_before_next_label(value)
    return _clean_raw(value), prefix


def _match_ocr_label_prefix(text: str, field: str) -> tuple[str, str] | None:
    for pattern in _OCR_JOINED_LABEL_PATTERNS.get(field, ()):
        match = _match_label_prefix(text, pattern)
        if match:
            return match
    return None


def _match_generic_name(text: str) -> tuple[str, str] | None:
    # Generic labels are line-anchored and require a visible separator or a
    # line containing only the label.
    match = re.match(
        r"^\s*(?:\d+\s*[.)]\s*)?(name\s+of\s+(?:the\s+)?child|name|child['’]s\s+name|candidate['’]s\s+name)"
        r"(?::|：|[-–—]\s*|\s{2,}|$)(.*)$",
        text,
        re.IGNORECASE,
    )
    if not match:
        return None
    value = _truncate_before_next_label(match.group(2).strip())
    return _clean_raw(value), match.group(1)


def _following_value(lines: list[_TextLine], index: int, field: str) -> str:
    if field in {"present_address", "document_address"}:
        collected: list[str] = []
        for next_line in lines[index + 1 : index + 6]:
            if _looks_like_any_label(next_line):
                break
            if not next_line.text.strip():
                if collected:
                    break
                continue
            collected.append(next_line.text.strip())
        return _clean_raw(" ".join(collected))
    for next_line in lines[index + 1 : index + 3]:
        if _looks_like_any_label(next_line):
            return ""
        if next_line.text.strip():
            value = _truncate_before_next_label(next_line.text.strip())
            return _clean_raw(value)
    return ""


def _looks_like_any_label(line: _TextLine | str) -> bool:
    text = line.text if isinstance(line, _TextLine) else line
    if any(_match_label_prefix(text, pattern) is not None for pattern in _FIELD_LABEL_PATTERNS.values()):
        return True
    if _match_generic_name(text):
        return True
    return isinstance(line, _TextLine) and line.method == "ocr" and any(
        _match_ocr_label_prefix(text, field) is not None for field in _OCR_JOINED_LABEL_PATTERNS
    )


def _truncate_before_next_label(value: str) -> str:
    if not value:
        return value
    earliest: int | None = None
    for pattern in _FIELD_LABEL_PATTERNS.values():
        match = re.search(r"(?:\s{2,}|\s+)(?:" + pattern.pattern + r")(?=\s*(?::|：|[-–—]|\s{2,}|$))", value, re.I)
        if match and (earliest is None or match.start() < earliest):
            earliest = match.start()
    if earliest is not None:
        return value[:earliest].strip()
    return value


def _clean_raw(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip(" \t:;,-–—")[:MAX_RAW_FIELD_CHARS]


def _field_candidate(field: str, raw: str, line: _TextLine, source_label: str) -> dict[str, Any]:
    value: Any = re.sub(r"\s+", " ", raw).strip()
    ambiguous = False
    candidates: list[str] = []
    confidence = line.confidence

    if field in {"date_of_birth", "holder_date_of_birth", "appointment_date"}:
        value, ambiguous, candidates, _date_note = _normalize_date(raw)
    elif field == "application_type":
        lower = raw.casefold()
        has_fresh = bool(re.search(r"\bfresh\b", lower))
        has_reissue = bool(re.search(r"\bre\s*[- ]?issue\b", lower))
        if has_fresh != has_reissue:
            value = "fresh" if has_fresh else "reissue"
        else:
            value = None
            ambiguous = True
    elif field == "scheme":
        lower = raw.casefold()
        has_normal = bool(re.search(r"\bnormal\b", lower))
        has_tatkaal = bool(re.search(r"\btat(?:kaal|kal)\b", lower))
        if has_normal != has_tatkaal:
            value = "normal" if has_normal else "tatkaal"
        else:
            value = None
            ambiguous = True
    elif field == "pin":
        digits = re.sub(r"\D", "", raw)
        value = digits if len(digits) == 6 else None
        ambiguous = value is None
    elif field == "objection_code":
        match = re.fullmatch(r"\s*OBJ\s*[-:#]?\s*(\d{2})\s*", raw, re.IGNORECASE)
        value = f"OBJ{match.group(1)}" if match else None
        ambiguous = value is None
    elif field in {
        "applicant_name",
        "given_name",
        "father_name",
        "mother_name",
        "spouse_name",
        "holder_name",
    }:
        value = re.sub(r"\s+", " ", raw).strip(" \t:;,-–—")
        if not _plausible_name(value):
            value = None
            ambiguous = True
        elif (
            field == "applicant_name"
            and line.method == "ocr"
            and re.search(r"\d", raw)
        ):
            # OCR can confuse O/0 and I/1 inside names. Do not silently turn an
            # identifier-like or mixed alphanumeric reading into a profile value.
            value = None
            ambiguous = True
            candidates = [raw]
    elif field in {
        "present_address",
        "document_address",
        "appointment_location",
        "reissue_reason",
        "place_of_birth",
        "employment_type",
    }:
        value = re.sub(r"\s+", " ", raw).strip()
        if not value or len(value) > 600:
            value = None
            ambiguous = True

    candidate: dict[str, Any] = {
        "value": value,
        "raw": raw,
        "page": line.page,
        "method": line.method,
        "confidence": confidence,
        "source_label": source_label,
    }
    if ambiguous:
        candidate["ambiguous"] = True
        if candidates:
            candidate["candidates"] = candidates
    if field in {"date_of_birth", "holder_date_of_birth", "appointment_date"}:
        _, date_ambiguous, date_candidates, date_note = _normalize_date(raw)
        if date_ambiguous:
            candidate["ambiguous"] = True
            if date_candidates:
                candidate["candidates"] = date_candidates
            candidate["date_note"] = date_note
    if field == "pin" and ambiguous:
        candidate["validation_note"] = "PIN must contain exactly six digits."
    if (
        field == "applicant_name"
        and ambiguous
        and line.method == "ocr"
        and re.search(r"\d", raw)
    ):
        if not re.search(r"\s", raw) and re.search(r"[^\W\d_]", raw, re.UNICODE):
            candidate["validation_note"] = (
                f"Ambiguous OCR applicant-name reading {raw!r} is one unspaced alphanumeric token. "
                "Verify its exact text against the source; no name spacing was inferred."
            )
        else:
            candidate["validation_note"] = (
                f"Ambiguous OCR applicant-name reading {raw!r} contains digits. "
                "Verify every character against the source; no OCR correction was inferred."
            )
    return candidate


def _normalize_date(raw: str) -> tuple[str | None, bool, list[str], str | None]:
    # Try the first date in the labelled value so appointment time can follow it.
    iso_match = _DATE_PATTERNS[0].search(raw)
    if iso_match:
        year, month, day = map(int, iso_match.groups())
        try:
            return date(year, month, day).isoformat(), False, [], None
        except ValueError:
            return None, True, [], "The labelled date is invalid."

    numeric = _DATE_PATTERNS[1].search(raw)
    if numeric:
        first, second, year = map(int, numeric.groups())
        if first > 12 and second <= 12:
            parsed = (year, second, first)
        elif second > 12 and first <= 12:
            parsed = (year, first, second)
        elif first == second and 1 <= first <= 12:
            parsed = (year, first, second)
        elif 1 <= first <= 12 and 1 <= second <= 12:
            a = _valid_iso(year, second, first)
            b = _valid_iso(year, first, second)
            options = _dedupe([item for item in (a, b) if item])
            return None, True, options, "The numeric date is ambiguous between day-first and month-first formats."
        else:
            return None, True, [], "The labelled date is invalid."
        iso = _valid_iso(*parsed)
        if iso:
            return iso, False, [], None
        return None, True, [], "The labelled date is invalid."

    # Month names have an explicit order and can be normalized safely.
    value = re.sub(r"[,]+", " ", raw.strip())
    for fmt in ("%d %B %Y", "%d %b %Y", "%B %d %Y", "%b %d %Y"):
        try:
            return datetime.strptime(value, fmt).date().isoformat(), False, [], None
        except ValueError:
            continue
    if re.fullmatch(r"\d{4}", raw.strip()):
        return None, True, [], "Only a year was present; a complete date could not be normalized."
    return None, True, [], "No complete, recognizable date was present under the date label."


def _valid_iso(year: int, month: int, day: int) -> str | None:
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


def _plausible_name(value: str) -> bool:
    if not value or len(value) > 140 or not re.search(r"[^\W\d_]", value, re.UNICODE):
        return False
    if re.search(r"\b(?:date of birth|present address|father name|mother name|fresh|reissue|normal|tatkaal)\b", value, re.I):
        return False
    return True


def _looks_like_public_reference_material(text: str) -> bool:
    """Keep official guidance and rule notices from becoming applicant evidence."""
    sample = " ".join(text.casefold().split())
    if re.search(
        r"\binstructions\s+for\s+filling\s+of\s+passport\s+application\s+form\b",
        sample,
    ):
        return True
    if re.search(r"\bcitizen[’']?s?\s+charter\b", sample):
        return True
    gazette_rule = re.search(r"\bg\W*s\W*r\W*\d+\s*\(\s*[a-z]\s*\)", sample)
    return bool(
        gazette_rule
        and "extraordinary" in sample
        and re.search(r"\bregd\.?\s*no\.?\s*d\.?\s*l\.?", sample)
    )


def _infer_document_type(text: str) -> str:
    sample = text.casefold()
    if re.search(r"\b(?:passport\s+)?objection\s+(?:notice|letter|memo)\b|\b(?:notice|letter|memo)\s+of\s+objection\b", sample):
        return "objection_notice"
    if re.search(r"\b(?:appointment\s+(?:confirmation|receipt)|appointment\s+details|payment\s+receipt|passport\s+application\s+receipt)\b", sample):
        return "receipt"
    if re.search(r"\bundertaking\s+for\s+tatk(?:aa|a)l\s+scheme\b", sample):
        return "tatkaal_undertaking"
    if re.search(r"\b(?:passport\s+application\s+form|application\s+for\s+(?:an?\s+)?indian\s+passport|passport\s+application)\b", sample):
        return "application"
    if re.search(r"\b(?:spouse['’]s\s+passport|passport\s+of\s+(?:the\s+)?spouse)\b", sample):
        return "spouse_passport"
    if re.search(r"\b(?:birth\s+certificate|certificate\s+of\s+birth|registrar\s+of\s+births?)\b", sample):
        return "birth_certificate"
    if re.search(r"\b(?:matriculation\s+certificate|secondary\s+school\s+certificate|class\s+(?:10|x)\s+(?:marksheet|certificate)|board\s+of\s+secondary)\b", sample):
        return "matriculation_certificate"
    if re.search(r"\b(?:aadhaar|aadhar|unique\s+identification\s+authority\s+of\s+india|uidai)\b", sample):
        return "aadhaar"
    if re.search(r"\b(?:old\s+passport|previous\s+passport|passport\s+issued\s+on)\b", sample):
        return "old_passport"
    if re.search(r"\b(?:permanent\s+account\s+number\s+card|income\s+tax\s+department\s+pan|pan\s+card)\b", sample):
        return "pan"
    if re.search(r"\b(?:driving\s+licen[cs]e|driver['’]s\s+licen[cs]e)\b", sample):
        return "driving_licence"
    if re.search(r"\b(?:elector(?:al)?\s+photo\s+identity\s+card|voter\s+identity\s+card|voter\s+id)\b", sample):
        return "voter_id"
    if re.search(r"\b(?:life\s+insurance\s+policy|life\s+assured|policy\s+holder)\b", sample):
        return "life_insurance_policy"
    if re.search(r"\b(?:water\s+(?:supply\s+)?bill|water\s+connection)\b", sample):
        return "water_bill"
    if re.search(r"\b(?:electricity\s+(?:bill|connection)|power\s+bill)\b", sample):
        return "electricity_bill"
    if re.search(r"\b(?:telephone\s+(?:bill|connection)|landline\s+bill)\b", sample):
        return "telephone_bill"
    if re.search(r"\b(?:gas\s+connection|lpg\s+connection|domestic\s+gas\s+consumer)\b", sample):
        return "gas_connection"
    if re.search(r"\b(?:property\s+tax\s+assessment|tax\s+assessment\s+order|municipal\s+assessment)\b", sample):
        return "tax_assessment_order"
    if re.search(r"\b(?:employer\s+(?:address\s+)?certificate|employee\s+address\s+certificate)\b", sample):
        return "employer_address_certificate"
    if re.search(r"\b(?:rent\s+agreement|rental\s+agreement|lease\s+agreement)\b", sample):
        return "rent_agreement"
    if re.search(r"\b(?:bank\s+passbook|passbook\s+account)\b", sample):
        return "bank_passbook"
    if re.search(r"\b(?:government\s+service\s+record|government\s+employee\s+service\s+book|service\s+book)\b", sample):
        return "government_service_record"
    return "other"


def _text_signal_count(text: str) -> int:
    return sum(character.isalnum() for character in text)


def _limit_text(text: str, limit: int, result_warnings: list[str]) -> str:
    if len(text) <= limit:
        return text
    result_warnings.append("A page's extracted text was truncated at the per-page character limit.")
    return text[:limit]


def _dedupe(values: Iterable[Any]) -> list[Any]:
    result: list[Any] = []
    seen: set[str] = set()
    for value in values:
        key = repr(value)
        if key not in seen:
            seen.add(key)
            result.append(value)
    return result

