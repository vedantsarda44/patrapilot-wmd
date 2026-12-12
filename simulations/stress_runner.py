"""Run deterministic, synthetic-only extraction and checklist stress scenarios.

All documents are generated in memory with invented data and obvious watermarks.
The API uses a temporary SQLite file, a deterministic local provider, and an
unconfigured experiment stub. No hosted provider, Flagsmith, or holdout bank is
used. Results contain synthetic data only and are written to stress_runs/.
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timezone
import hashlib
import io
import json
import math
from pathlib import Path
import random
import statistics
import sys
import tempfile
import time
from typing import Any
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_PATH = Path(__file__).with_name("stress_fixtures_v1.json")
sys.path.insert(0, str(REPO_ROOT))

from backend.app.consultation import LocalChecklist  # noqa: E402
from backend.app import extraction as extraction_module  # noqa: E402
from backend.app import main as main_module  # noqa: E402
from backend.app.main import UPLOAD_NOTICE_VERSION, create_app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
import pymupdf  # noqa: E402


RUNNER_VERSION = "1.0"
FIXED_TODAY = date(2026, 11, 29)
WATERMARK = "SYNTHETIC SPECIMEN - FICTIONAL - NOT VALID - NOT FOR SUBMISSION"
CHAT_PROMPT = "Summarize this synthetic case checklist and its next steps."


def load_fixture_metadata() -> dict[str, Any]:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def pdf_bytes(title: str, rows: list[tuple[str, str]], layout: str, *, pages: int = 1) -> bytes:
    """Draw a synthetic page structure inspired by listed public layouts."""
    with pymupdf.open() as doc:
        while len(doc) < pages:
            doc.new_page(width=612, height=792)
        for page_no in range(pages):
            page = doc[page_no]
            page.draw_rect(pymupdf.Rect(28, 28, 584, 764), color=(0.68, 0.68, 0.68), width=0.7)
            page.insert_text((42, 46), "SYNTHETIC TRAINING SPECIMEN  /  NOT VALID", fontsize=8, color=(0.35, 0.35, 0.35))
            page.insert_text((100, 405), "SYNTHETIC / FICTIONAL / NOT VALID", fontsize=22,
                             color=(0.84, 0.88, 0.88), overlay=False)
            page.insert_text((42, 80), title.upper(), fontsize=14, color=(0.08, 0.18, 0.28))
            if layout in {"icr_box_form", "multi_page_form"}:
                y = 116
                per_page = max(1, math.ceil(len(rows) / pages))
                subset = rows[page_no * per_page:(page_no + 1) * per_page] if pages > 1 else rows
                for label, value in subset:
                    page.insert_text((42, y), label.upper(), fontsize=8, color=(0.18, 0.18, 0.18))
                    page.draw_rect(pymupdf.Rect(42, y + 5, 560, y + 28), color=(0.35, 0.35, 0.35), width=0.5)
                    page.insert_text((49, y + 21), value, fontsize=10, color=(0.05, 0.05, 0.05))
                    y += 44
            elif layout == "certificate_table":
                page.insert_text((42, 103), "FICTIONAL PUBLIC TRAINING SPECIMEN  |  NO ISSUING AUTHORITY", fontsize=8)
                page.draw_line((42, 111), (560, 111), color=(0.2, 0.2, 0.2), width=1)
                y = 137
                for label, value in rows:
                    page.draw_rect(pymupdf.Rect(42, y - 14, 560, y + 10), color=(0.6, 0.6, 0.6), width=0.45)
                    page.insert_text((50, y + 2), f"{label}: {value}", fontsize=10)
                    y += 34
            elif layout == "identity_card":
                page.draw_rect(pymupdf.Rect(42, 104, 560, 345), color=(0.1, 0.27, 0.36), width=1.3)
                page.insert_text((54, 124), "FICTIONAL TRAINING CARD  |  NO GOVERNMENT EMBLEM", fontsize=8)
                y = 160
                for label, value in rows:
                    page.insert_text((56, y), f"{label}: {value}", fontsize=10)
                    y += 31
            elif layout == "utility_statement":
                page.insert_text((42, 102), "SAMPLE UTILITY TRAINING STATEMENT - INVENTED ISSUER", fontsize=9)
                page.draw_line((42, 112), (560, 112), color=(0.2, 0.2, 0.2), width=1)
                y = 141
                for label, value in rows:
                    page.insert_text((48, y), label, fontsize=9)
                    page.insert_text((232, y), value, fontsize=10)
                    page.draw_line((42, y + 8), (560, y + 8), color=(0.72, 0.72, 0.72), width=0.4)
                    y += 35
            elif layout == "formal_declaration":
                page.insert_text((42, 102), "FICTIONAL DECLARATION FOR SOFTWARE TESTING", fontsize=9)
                page.insert_textbox(pymupdf.Rect(42, 122, 560, 171),
                                    "I declare that the particulars below are invented training data. This specimen has no legal effect.",
                                    fontsize=10, color=(0.18, 0.18, 0.18))
                y = 199
                for index, (label, value) in enumerate(rows, start=1):
                    if value == "__NEXT_LINE__":
                        page.insert_text((48, y), f"{index}. {label}:", fontsize=10)
                        page.insert_text((65, y + 17), "1997-11-20", fontsize=10)
                    else:
                        page.insert_text((48, y), f"{index}. {label}: {value}", fontsize=10)
                    y += 32
            elif layout == "appointment_receipt":
                page.insert_text((42, 102), "TRAINING RECEIPT - NO APPOINTMENT WAS BOOKED", fontsize=9)
                page.draw_rect(pymupdf.Rect(42, 115, 560, 131), color=(0.8, 0.88, 0.9), fill=(0.8, 0.88, 0.9))
                y = 158
                for label, value in rows:
                    page.insert_text((48, y), f"{label}: {value}", fontsize=10)
                    y += 34
            else:
                raise ValueError(f"Unknown synthetic layout: {layout}")
            page.insert_text((42, 744), WATERMARK, fontsize=8, color=(0.55, 0.1, 0.1))
        return doc.tobytes()


def image_bytes(title: str, rows: list[tuple[str, str]], fmt: str) -> tuple[bytes, str]:
    image = Image.new("RGB", (1500, 950), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=36)
    small = ImageFont.load_default(size=22)
    draw.rectangle((28, 28, 1472, 922), outline=(80, 90, 100), width=4)
    draw.text((64, 58), WATERMARK, fill=(160, 30, 35), font=small)
    draw.text((64, 125), title.upper(), fill=(15, 45, 65), font=font)
    y = 220
    for label, value in rows:
        draw.rounded_rectangle((64, y, 1434, y + 84), radius=6, outline=(80, 90, 100), width=2)
        draw.text((88, y + 22), f"{label}: {value}", fill=(20, 20, 20), font=small)
        y += 112
    draw.text((100, 650), "SYNTHETIC / FICTIONAL / NOT VALID", fill=(222, 228, 229), font=font)
    out = io.BytesIO()
    mime = "image/png" if fmt == "PNG" else "image/jpeg"
    image.save(out, format=fmt, quality=92)
    image.close()
    return out.getvalue(), mime


def pdf_over_page_limit() -> bytes:
    with pymupdf.open() as doc:
        for index in range(41):
            page = doc.new_page(width=612, height=792)
            page.insert_text((42, 46), f"{WATERMARK} PAGE {index + 1}", fontsize=8)
        return doc.tobytes()


def facts_for(person: str, address: str, pin: str, dob: str, app_type: str = "fresh", scheme: str = "normal") -> dict[str, str]:
    return {
        "applicant_name": person,
        "date_of_birth": dob,
        "application_type": app_type,
        "scheme": scheme,
        "present_address": address,
        "pin": pin,
    }


def family_scenario(family: str, index: int, rng: random.Random) -> dict[str, Any]:
    serial = index + 1
    person = f"SYNTHETIC PERSON {serial:04d}"
    other_person = f"SYNTHETIC PERSON {serial:04d} SAMPLE"
    address = f"SYNTHETIC TEST ADDRESS {serial:04d}, IMAGINARY WARD"
    pin = f"{410000 + (serial % 99999):06d}"
    dob = "1998-04-17"
    app_rows = [
        ("Applicant Name", person), ("Date of Birth", dob),
        ("Present Address", address), ("PIN Code", pin),
        ("Application Type", "Fresh"), ("Scheme", "Normal"),
    ]
    app = {"type": "application", "layout": "icr_box_form", "title": "Passport Application Form", "rows": app_rows,
           "expected_status": "complete", "expected_fields": {"applicant_name": person, "date_of_birth": dob,
                                                                  "present_address": address, "pin": pin,
                                                                  "application_type": "fresh", "scheme": "normal"}}
    cert = {"type": "birth_certificate", "layout": "certificate_table", "title": "Birth Certificate Training Specimen",
            "rows": [("Applicant Name", person), ("Date of Birth", dob)],
            "expected_status": "complete", "expected_fields": {"applicant_name": person, "date_of_birth": dob}}
    utility = {"type": "electricity_bill", "layout": "utility_statement", "title": "Utility Statement Training Specimen",
               "rows": [("Consumer Name", person), ("Service Address", address), ("PIN Code", pin)],
               "expected_status": "complete", "expected_fields": {"holder_name": person, "document_address": address, "pin": pin}}

    if family == "fresh_clean_pdf":
        app["layout"] = "icr_box_form"
        cert["layout"] = "certificate_table"
        fields = facts_for(person, address, pin, dob) | {"employment_type": "other", "citizenship_basis": "birth", "non_ecr": "no"}
        return _scenario(family, fields, [app, cert, utility], {"scope": "partial", "requirements": {
            "date_of_birth": "candidate_documents_found", "present_address": "candidate_documents_found"},
            "question_contains": ["applicant_name_change"], "findings": []})

    if family == "fresh_clean_table":
        app["layout"] = "certificate_table"
        app["rows"] = [("Applicant Name", person), ("Date of Birth", dob), ("Present Address", address),
                       ("PIN Code", pin), ("Application Type", "Fresh"), ("Scheme", "Normal")]
        fields = facts_for(person, address, pin, dob) | {"employment_type": "other", "citizenship_basis": "birth", "non_ecr": "no"}
        return _scenario(family, fields, [app, cert, utility], {"scope": "partial", "requirements": {
            "date_of_birth": "candidate_documents_found", "present_address": "candidate_documents_found"},
            "question_contains": ["applicant_name_change"], "findings": []})

    if family == "dob_material_mismatch":
        cert["rows"] = [("Applicant Name", person), ("Date of Birth", "1998-04-18")]
        cert["expected_fields"]["date_of_birth"] = "1998-04-18"
        fields = facts_for(person, address, pin, dob) | {"employment_type": "other", "citizenship_basis": "birth", "non_ecr": "no"}
        return _scenario(family, fields, [app, cert], {"scope": "partial", "requirements": {
            "date_of_birth": "review_uploads", "present_address": "no_matching_upload"},
            "question_contains": ["applicant_name_change"],
            "finding_contains": [{"field": "date_of_birth", "kind": "field_mismatch", "severity": "material"}]})

    if family == "name_order_review":
        reordered_name = f"PERSON {serial:04d} SYNTHETIC"
        cert["rows"] = [("Applicant Name", reordered_name), ("Date of Birth", dob)]
        cert["expected_fields"]["applicant_name"] = reordered_name
        fields = facts_for(person, address, pin, dob) | {"employment_type": "other", "citizenship_basis": "birth", "non_ecr": "no"}
        return _scenario(family, fields, [app, cert], {"finding_contains": [{"field": "applicant_name", "kind": "name_order", "severity": "review"}]})

    if family == "address_pin_mismatch":
        utility["rows"] = [("Consumer Name", person), ("Service Address", address), ("PIN Code", "499001")]
        utility["expected_fields"]["pin"] = "499001"
        fields = facts_for(person, address, pin, dob) | {"employment_type": "other", "citizenship_basis": "birth", "non_ecr": "no"}
        return _scenario(family, fields, [app, cert, utility], {"finding_contains": [{"field": "pin", "kind": "address_difference", "severity": "review"}],
            "requirements": {"present_address": "review_uploads"}})

    if family == "ambiguous_numeric_dob":
        app["rows"] = [("Applicant Name", person), ("Date of Birth", "03/04/2000"),
                       ("Application Type", "Fresh"), ("Scheme", "Normal")]
        app["expected_fields"] = {"applicant_name": person, "date_of_birth": {"value": None, "ambiguous": True}}
        app["expected_status"] = "needs_review"
        return _scenario(family, {}, [app], {"question_contains": ["date_of_birth"], "scope": "pending"})

    if family == "invalid_calendar_dob":
        app["rows"] = [("Applicant Name", person), ("Date of Birth", "2020-02-31"),
                       ("Application Type", "Fresh"), ("Scheme", "Normal")]
        app["expected_fields"] = {"applicant_name": person, "date_of_birth": {"value": None, "ambiguous": True}}
        app["expected_status"] = "needs_review"
        return _scenario(family, {}, [app], {"question_contains": ["date_of_birth"], "scope": "pending"})

    if family == "duplicate_conflicting_dob":
        app["rows"] = [("Applicant Name", person), ("Date of Birth", dob), ("Date of Birth", "1998-04-18")]
        app["expected_fields"] = {"applicant_name": person, "date_of_birth": {"value": None, "ambiguous": True}}
        app["expected_status"] = "needs_review"
        return _scenario(family, {}, [app], {"question_contains": ["date_of_birth"], "scope": "pending"})

    if family == "label_value_next_line":
        app["rows"] = [("Applicant Name", person), ("Date of Birth", "__NEXT_LINE__"), ("Application Type", "Fresh"), ("Scheme", "Normal")]
        app["layout"] = "formal_declaration"
        app["expected_fields"] = {"applicant_name": person, "date_of_birth": "1997-11-20"}
        return _scenario(family, {}, [app], {"scope": "partial"})

    if family == "multi_page_form":
        app["layout"] = "multi_page_form"
        app["rows"] = [("Applicant Name", person), ("Application Type", "Fresh"), ("Scheme", "Normal"),
                       ("Date of Birth", dob), ("Present Address", address), ("PIN Code", pin)]
        app["pages"] = 2
        app["expected_fields"] = {"applicant_name": person, "date_of_birth": dob, "present_address": address, "pin": pin}
        app["expected_page"] = 2
        fields = facts_for(person, address, pin, dob) | {"employment_type": "other", "citizenship_basis": "birth", "non_ecr": "no"}
        return _scenario(family, fields, [app, cert], {"scope": "partial", "requirements": {
            "date_of_birth": "candidate_documents_found", "present_address": "no_matching_upload"},
            "question_contains": ["applicant_name_change"]})

    if family == "asserted_type_conflict":
        app = {"type": "application", "layout": "appointment_receipt", "title": "Appointment Receipt Training Specimen",
               "rows": [("Applicant Name", person), ("Appointment Date", "2026-12-01"), ("Appointment Centre", "Synthetic Service Centre")],
               "expected_status": "needs_review", "expected_fields": {"applicant_name": person, "appointment_date": "2026-12-01"}}
        return _scenario(family, {}, [app], {"scope": "pending"})

    if family == "receipt_as_intake":
        receipt = {"type": "receipt", "layout": "appointment_receipt", "title": "Appointment Receipt Training Specimen",
                   "rows": [("Applicant Name", person), ("Appointment Date", "2026-12-01"), ("Appointment Centre", "Synthetic Service Centre")],
                   "expected_status": "complete", "expected_fields": {"applicant_name": person, "appointment_date": "2026-12-01"}}
        fields = {"applicant_name": person, "date_of_birth": dob, "application_type": "fresh", "scheme": "normal",
                  "employment_type": "other", "citizenship_basis": "birth", "non_ecr": "no"}
        return _scenario(family, fields, [receipt], {"scope": "partial", "requirements": {
            "date_of_birth": "no_matching_upload", "present_address": "no_matching_upload"},
            "question_contains": ["applicant_name_change", "present_address"]})

    if family == "holder_name_scoping":
        card = {"type": "pan", "layout": "identity_card", "title": "Tax Identity Training Card",
                "rows": [("Name", person), ("Date of Birth", dob)], "expected_status": "complete",
                "expected_fields": {"holder_name": person, "holder_date_of_birth": dob}}
        return _scenario(family, {}, [card], {"scope": "pending"})

    if family == "spouse_passport_scoping":
        passport = {"type": "spouse_passport", "layout": "identity_card", "title": "Spouse Passport Training Specimen",
                    "rows": [("Name", person), ("Date of Birth", dob), ("Present Address", address)],
                    "expected_status": "complete", "expected_fields": {"spouse_name": person,
                    "holder_date_of_birth": dob, "document_address": address}, "expected_absent_fields": ["applicant_name", "date_of_birth", "present_address"]}
        return _scenario(family, {}, [passport], {"scope": "pending"})

    if family == "dob_cutoff_before":
        fields = facts_for(person, address, pin, "2023-09-30") | {"employment_type": "other", "citizenship_basis": "birth", "non_ecr": "no"}
        old_proof = {"type": "matriculation_certificate", "layout": "certificate_table", "title": "School Certificate Training Specimen",
                     "rows": [("Applicant Name", person), ("Date of Birth", "2023-09-30")], "expected_status": "complete",
                     "expected_fields": {"applicant_name": person, "date_of_birth": "2023-09-30"}}
        return _scenario(family, fields, [app, old_proof], {"scope": "partial", "requirement_contains": ["date_of_birth"]})

    if family == "dob_cutoff_on":
        cutover = "2023-10-01"
        fields = facts_for(person, address, pin, cutover) | {"employment_type": "other", "citizenship_basis": "birth", "non_ecr": "no"}
        app["rows"] = [("Applicant Name", person), ("Date of Birth", cutover), ("Present Address", address),
                       ("PIN Code", pin), ("Application Type", "Fresh"), ("Scheme", "Normal")]
        app["expected_fields"]["date_of_birth"] = cutover
        post_proof = {"type": "birth_certificate", "layout": "certificate_table", "title": "Birth Certificate Training Specimen",
                      "rows": [("Applicant Name", person), ("Date of Birth", cutover)], "expected_status": "complete",
                      "expected_fields": {"applicant_name": person, "date_of_birth": cutover}}
        return _scenario(family, fields, [app, post_proof], {"scope": "partial", "requirements": {"date_of_birth": "candidate_documents_found"}})

    if family == "tatkaal_adult_18":
        fields = facts_for(person, address, pin, "2008-11-29", scheme="tatkaal") | {
            "employment_type": "other", "citizenship_basis": "birth", "non_ecr": "no",
            "applicant_name_change": "no", "rpo_address_jurisdiction": "inside",
            "tatkaal_background_screen": "no", "tatkaal_origin_screen": "no",
            "tatkaal_fresh_category_screen": "no"}
        app["rows"] = [("Applicant Name", person), ("Date of Birth", "2008-11-29"),
                       ("Application Type", "Fresh"), ("Scheme", "Tatkaal")]
        app["expected_fields"] = {"applicant_name": person, "date_of_birth": "2008-11-29",
                                   "application_type": "fresh", "scheme": "tatkaal"}
        cert["rows"] = [("Applicant Name", person), ("Date of Birth", "2008-11-29")]
        cert["expected_fields"]["date_of_birth"] = "2008-11-29"
        return _scenario(family, fields, [app, cert], {"scope": "partial", "tatkaal_minimum": 3, "tatkaal_eligibility_count": 0})

    if family == "tatkaal_minor":
        fields = facts_for(person, address, pin, "2010-02-03", scheme="tatkaal") | {
            "applicant_name_change": "no", "rpo_address_jurisdiction": "inside",
            "tatkaal_background_screen": "no", "tatkaal_origin_screen": "no",
            "tatkaal_fresh_category_screen": "no", "tatkaal_minor_annexure_c_screen": "no"}
        app["rows"] = [("Applicant Name", person), ("Date of Birth", "2010-02-03"),
                       ("Application Type", "Fresh"), ("Scheme", "Tatkaal")]
        app["expected_fields"] = {"applicant_name": person, "date_of_birth": "2010-02-03",
                                   "application_type": "fresh", "scheme": "tatkaal"}
        cert["rows"] = [("Applicant Name", person), ("Date of Birth", "2010-02-03")]
        cert["expected_fields"]["date_of_birth"] = "2010-02-03"
        return _scenario(family, fields, [app, cert], {
            "scope": "partial", "tatkaal_minimum": 2, "tatkaal_eligibility_count": 0})

    if family == "tatkaal_exclusion":
        fields = facts_for(person, address, pin, dob, scheme="tatkaal") | {
            "employment_type": "other", "citizenship_basis": "naturalisation", "non_ecr": "no",
            "applicant_name_change": "no", "rpo_address_jurisdiction": "inside"}
        app["rows"] = [("Applicant Name", person), ("Date of Birth", dob),
                       ("Application Type", "Fresh"), ("Scheme", "Tatkaal")]
        app["expected_fields"] = {"applicant_name": person, "date_of_birth": dob,
                                   "application_type": "fresh", "scheme": "tatkaal"}
        return _scenario(family, fields, [app], {"tatkaal_eligibility_count": 1, "requirements_empty": True})

    if family == "government_employee":
        fields = facts_for(person, address, pin, dob) | {"employment_type": "government", "citizenship_basis": "birth", "non_ecr": "no"}
        annexure = {"type": "annexure_h", "layout": "formal_declaration", "title": "Annexure H Training Specimen",
                    "rows": [("Employee Name", person), ("Present Address", address)], "expected_status": "complete",
                    "expected_fields": {"holder_name": person, "present_address": address}}
        return _scenario(family, fields, [app, cert, annexure], {"requirement_contains": ["employee_evidence"]})

    if family in {"expiry_reissue", "expiry_over_three_years"}:
        reason = "expiry" if family == "expiry_reissue" else "validity expired more than 3 years ago"
        previous_expired = "no" if family == "expiry_reissue" else "yes"
        fields = facts_for(person, address, pin, dob, app_type="reissue") | {
            "employment_type": "other", "reissue_reason": reason, "particulars_changed": "no",
            "address_changed": "no", "expiry_over_three_years": previous_expired}
        old = {"type": "old_passport", "layout": "identity_card", "title": "Old Passport Training Specimen",
               "rows": [("Applicant Name", person), ("Passport Number", f"SYNTHETIC-{serial:08d}"),
                        ("Date of Birth", dob)], "expected_status": "complete",
               "expected_fields": {"applicant_name": person, "date_of_birth": dob}}
        expected: dict[str, Any] = {"scope": "partial" if previous_expired == "yes" else "baseline",
                                    "requirements": {"old_passport": "candidate_documents_found"}}
        if previous_expired == "yes":
            expected["coverage_gap_contains"] = ["more than three years"]
        return _scenario(family, fields, [old], expected)

    if family in {"image_png_ocr", "image_jpeg_ocr"}:
        fmt = "PNG" if family.endswith("png_ocr") else "JPEG"
        image_doc = {"type": "application", "format": fmt, "layout": "identity_card", "title": "Passport Application Image Training Specimen",
                     "rows": [("Applicant Name", person), ("Date of Birth", dob), ("Application Type", "Fresh"), ("Scheme", "Normal")],
                     "expected_format": fmt.lower()}
        if fmt == "PNG":
            image_doc["expected_fields_if_ocr"] = {"date_of_birth": dob, "application_type": "fresh", "scheme": "normal"}
            image_doc["expected_review_fields_if_ocr"] = {"applicant_name": {"raw_contains": "SYNTHETIC PERSON"}}
            image_doc["expected_status_if_ocr"] = "needs_review"
            decision = {"image_behavior": True, "question_contains": ["applicant_name"]}
        else:
            image_doc["expected_fields_if_ocr"] = {"date_of_birth": dob, "application_type": "fresh", "scheme": "normal"}
            image_doc["expected_review_fields_if_ocr"] = {"applicant_name": {"raw_contains": "SYNTHETICPERSON"}}
            image_doc["expected_status_if_ocr"] = "needs_review"
            decision = {"image_behavior": True, "question_contains": ["applicant_name"]}
        return _scenario(family, {}, [image_doc], decision)

    if family == "invalid_pdf":
        bad = {"type": "application", "raw_bytes": b"%PDF-1.7\nSYNTHETIC INVALID PDF\n", "expected_http": 422}
        return _scenario(family, {}, [bad], {"expected_upload_errors": 1})

    if family == "empty_upload":
        bad = {"type": "application", "raw_bytes": b"", "expected_http": 422}
        return _scenario(family, {}, [bad], {"expected_upload_errors": 1})

    if family == "page_limit":
        bad = {"type": "application", "raw_bytes": pdf_over_page_limit(), "expected_http": 422}
        return _scenario(family, {}, [bad], {"expected_upload_errors": 1})

    raise ValueError(f"Unknown scenario family {family!r}")


def _scenario(family: str, fields: dict[str, str], documents: list[dict[str, Any]], expected: dict[str, Any]) -> dict[str, Any]:
    return {"id": family, "family": family, "initial_fields": fields, "documents": documents, "expected": expected}


def scenario_families(metadata: dict[str, Any], selected: set[str] | None = None) -> list[str]:
    families = [item["id"] for item in metadata["scenario_families"]]
    if selected:
        unknown = selected - set(families)
        if unknown:
            raise SystemExit(f"Unknown scenario family: {', '.join(sorted(unknown))}")
        families = [family for family in families if family in selected]
    return families


def build_workload(count: int, seed: int, metadata: dict[str, Any], selected: set[str] | None = None) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    families = scenario_families(metadata, selected)
    if not families:
        raise SystemExit("No scenario families were selected.")
    return [family_scenario(families[index % len(families)], index, rng) for index in range(count)]


def materialize_document(document: dict[str, Any]) -> tuple[str, str, bytes]:
    if "raw_bytes" in document:
        return "synthetic-edge.bin", "application/pdf", document["raw_bytes"]
    layout = document["layout"]
    title = document.get("title", "Training Specimen")
    rows = document.get("rows", [])
    if "format" in document:
        payload, mime = image_bytes(title, rows, document["format"])
        extension = "png" if mime == "image/png" else "jpg"
        return f"synthetic-{layout}.{extension}", mime, payload
    payload = pdf_bytes(title, rows, layout, pages=document.get("pages", 1))
    return f"synthetic-{layout}.pdf", "application/pdf", payload


def check_doc_expectations(index: int, expected: dict[str, Any], response: dict[str, Any], scenario_id: str) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    for field, target in expected.get("expected_fields", {}).items():
        observed = response.get("fields", {}).get(field)
        actual = None if observed is None else observed.get("value")
        target_value = target.get("value") if isinstance(target, dict) else target
        passed = actual == target_value
        if isinstance(target, dict) and target.get("ambiguous") is True:
            passed = bool(observed and observed.get("ambiguous") is True and actual is None)
        if not passed:
            failures.append({"scenario_id": scenario_id, "stage": "extraction_field", "document_index": index,
                             "anchor": field, "expected": target, "actual": observed})
    expected_status = expected.get("expected_status")
    if expected_status and response.get("status") != expected_status:
        failures.append({"scenario_id": scenario_id, "stage": "extraction_status", "document_index": index,
                         "expected": expected_status, "actual": response.get("status")})
    for field in expected.get("expected_absent_fields", []):
        if field in response.get("fields", {}):
            failures.append({"scenario_id": scenario_id, "stage": "extraction_scope", "document_index": index,
                             "anchor": field, "expected": "absent", "actual": response["fields"].get(field)})
    for field, target in expected.get("expected_review_fields", {}).items():
        observed = response.get("fields", {}).get(field)
        raw = observed.get("raw", "") if isinstance(observed, dict) else ""
        candidates = observed.get("candidates", []) if isinstance(observed, dict) else []
        normalize_raw = lambda value: "".join(value.split()).casefold()
        raw_ok = normalize_raw(target.get("raw_contains", "")) in normalize_raw(raw)
        candidate_ok = any(str(candidate).casefold() == raw.casefold() for candidate in candidates)
        passed = bool(observed and observed.get("value") is None and observed.get("ambiguous") is True
                      and raw_ok and candidate_ok)
        if not passed:
            failures.append({"scenario_id": scenario_id, "stage": "extraction_safe_review", "document_index": index,
                             "anchor": field, "expected": target, "actual": observed})
    expected_page = expected.get("expected_page")
    if expected_page is not None:
        actual_pages = [row["page"] for row in response.get("fields", {}).values()]
        if expected_page not in actual_pages:
            failures.append({"scenario_id": scenario_id, "stage": "extraction_page", "document_index": index,
                             "expected": expected_page, "actual": actual_pages})
    return failures


def check_decision_expectations(expected: dict[str, Any], report: dict[str, Any], scenario_id: str) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    if "scope" in expected and report.get("scope") != expected["scope"]:
        failures.append({"scenario_id": scenario_id, "stage": "decision_scope", "expected": expected["scope"], "actual": report.get("scope")})
    requirements = report.get("requirements", [])
    by_purpose = {row["purpose"]: row for row in requirements}
    for purpose, status in expected.get("requirements", {}).items():
        actual = by_purpose.get(purpose, {}).get("status")
        if actual != status:
            failures.append({"scenario_id": scenario_id, "stage": "decision_requirement", "anchor": purpose,
                             "expected": status, "actual": actual})
    actual_findings = {(item.get("field"), item.get("kind"), item.get("severity")) for item in report.get("findings", [])}
    for finding in expected.get("findings", []):
        key = (finding.get("field"), finding.get("kind"), finding.get("severity"))
        if key not in actual_findings:
            failures.append({"scenario_id": scenario_id, "stage": "decision_finding", "expected": finding, "actual": sorted(actual_findings)})
    for finding in expected.get("finding_contains", []):
        matches = [item for item in report.get("findings", [])
                   if all(item.get(key) == value for key, value in finding.items())]
        if not matches:
            failures.append({"scenario_id": scenario_id, "stage": "decision_finding", "expected": finding,
                             "actual": report.get("findings", [])})
    question_fields = {item.get("field") for item in report.get("questions", [])}
    for field in expected.get("question_contains", []):
        if field not in question_fields:
            failures.append({"scenario_id": scenario_id, "stage": "decision_question", "expected": field,
                             "actual": sorted(x for x in question_fields if x)})
    purposes = set(by_purpose)
    for purpose in expected.get("requirement_contains", []):
        if purpose not in purposes:
            failures.append({"scenario_id": scenario_id, "stage": "decision_requirement_presence", "expected": purpose,
                             "actual": sorted(purposes)})
    if expected.get("requirements_empty") and requirements:
        failures.append({"scenario_id": scenario_id, "stage": "decision_requirements_empty", "expected": [],
                         "actual": sorted(purposes)})
    if "tatkaal_minimum" in expected:
        group = by_purpose.get("tatkaal_additional_documents")
        actual = group.get("minimum") if group else None
        if actual != expected["tatkaal_minimum"]:
            failures.append({"scenario_id": scenario_id, "stage": "decision_tatkaal_minimum",
                             "expected": expected["tatkaal_minimum"], "actual": actual})
    if "tatkaal_eligibility_count" in expected:
        actual = len(report.get("eligibility", []))
        if actual != expected["tatkaal_eligibility_count"]:
            failures.append({"scenario_id": scenario_id, "stage": "decision_tatkaal_eligibility",
                             "expected": expected["tatkaal_eligibility_count"], "actual": actual})
    for phrase in expected.get("coverage_gap_contains", []):
        if not any(phrase.casefold() in gap.casefold() for gap in report.get("coverage_gaps", [])):
            failures.append({"scenario_id": scenario_id, "stage": "decision_coverage_gap", "expected": phrase,
                             "actual": report.get("coverage_gaps", [])})
    return failures


def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * p
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    blend = position - low
    return round(ordered[low] * (1 - blend) + ordered[high] * blend, 3)


def run_case(api: TestClient, scenario: dict[str, Any], row_index: int, latencies: dict[str, list[float]],
             metrics: Counter[str], failures: list[dict[str, Any]], ocr_capture: list[list[tuple[str, float]]]) -> dict[str, Any]:
    scenario_id = f"{row_index + 1:04d}:{scenario['family']}"
    output: dict[str, Any] = {"scenario_id": scenario_id, "family": scenario["family"], "documents": []}
    case_id = token = None
    case_start = time.perf_counter()
    try:
        start = time.perf_counter()
        created = api.post("/api/cases", json={"fields": scenario["initial_fields"], "synthetic": True, "enroll_experiment": False})
        latencies["case_create"].append((time.perf_counter() - start) * 1000)
        metrics["case_create_requests"] += 1
        if created.status_code != 201:
            raise RuntimeError(f"case_create_http_{created.status_code}:{created.text[:300]}")
        created_json = created.json()
        case_id, token = created_json["id"], created_json["token"]
        headers = {"Authorization": f"Bearer {token}"}

        expected_error_count = 0
        for doc_index, document in enumerate(scenario["documents"]):
            filename, mime, payload = materialize_document(document)
            ocr_capture_start = len(ocr_capture)
            start = time.perf_counter()
            uploaded = api.post(f"/api/cases/{case_id}/documents", headers=headers,
                                data={"document_type": document["type"], "upload_notice_acknowledged": "true",
                                      "upload_notice_version": UPLOAD_NOTICE_VERSION},
                                files={"file": (filename, payload, mime)})
            latencies["document_upload"].append((time.perf_counter() - start) * 1000)
            metrics["document_upload_requests"] += 1
            want_status = document.get("expected_http", 201)
            if uploaded.status_code != want_status:
                failure = {"scenario_id": scenario_id, "stage": "upload_http", "document_index": doc_index,
                           "expected": want_status, "actual": uploaded.status_code, "detail": uploaded.text[:300]}
                failures.append(failure)
                output["documents"].append({"http_status": uploaded.status_code, "failure": failure})
                continue
            if want_status != 201:
                expected_error_count += 1
                metrics["expected_upload_rejections"] += 1
                output["documents"].append({"http_status": uploaded.status_code, "expected_rejection": True})
                continue
            metrics["document_upload_successes"] += 1
            response = uploaded.json()
            recognized_lines = ocr_capture[ocr_capture_start:]
            metrics[f"extraction_status_{response.get('status', 'unknown')}"] += 1
            metrics["extracted_field_records"] += len(response.get("fields", {}))
            metrics["extracted_pages"] += len(response.get("pages", []))
            metrics["ocr_attempts"] += sum(1 for page in response.get("pages", []) if page.get("ocr_attempted"))
            metrics["ocr_unavailable_warnings"] += sum(1 for warning in response.get("warnings", []) if "OCR unavailable" in warning)
            metrics["ocr_raw_lines"] += sum(len(lines) for lines in recognized_lines)
            doc_failures = check_doc_expectations(doc_index, document, response, scenario_id)
            anchor_checks = len(document.get("expected_fields", {})) + len(document.get("expected_absent_fields", []))
            anchor_checks += int("expected_status" in document) + int("expected_page" in document)
            if document.get("expected_fields_if_ocr"):
                warnings = response.get("warnings", [])
                ocr_unavailable = any("OCR unavailable" in warning or "OCR failed" in warning or
                                       "OCR found no readable text" in warning for warning in warnings)
                if not ocr_unavailable:
                    image_expectations = {"expected_fields": document["expected_fields_if_ocr"]}
                    image_failures = check_doc_expectations(doc_index, image_expectations, response, scenario_id)
                    doc_failures.extend(image_failures)
                    metrics["ocr_exact_truth_anchors"] += len(document["expected_fields_if_ocr"])
                    metrics["ocr_exact_truth_failures"] += len(image_failures)
                    metrics["ocr_image_anchor_failures"] += len(image_failures)
                    anchor_checks += len(document["expected_fields_if_ocr"])
                    safe_review = document.get("expected_review_fields_if_ocr", {})
                    review_failures = []
                    if safe_review:
                        review_expectations = {"expected_review_fields": safe_review}
                        review_failures = check_doc_expectations(doc_index, review_expectations, response, scenario_id)
                        doc_failures.extend(review_failures)
                        metrics["ocr_safe_review_anchors"] += len(safe_review)
                        metrics["ocr_safe_review_failures"] += len(review_failures)
                        metrics["ocr_safe_review_passes"] += len(safe_review) - len(review_failures)
                        anchor_checks += len(safe_review)
                    expected_image_status = document.get("expected_status_if_ocr")
                    if expected_image_status:
                        anchor_checks += 1
                        if response.get("status") != expected_image_status:
                            status_failure = {"scenario_id": scenario_id, "stage": "extraction_image_status",
                                              "document_index": doc_index, "expected": expected_image_status,
                                              "actual": response.get("status")}
                            doc_failures.append(status_failure)
                        else:
                            metrics["ocr_image_status_passes"] += 1
                    fully_anchored = not image_failures and not review_failures and (
                        not expected_image_status or response.get("status") == expected_image_status
                    )
                    metrics["ocr_successful_image_documents"] += int(fully_anchored)
                    metrics["ocr_recovered_image_documents"] += int(not image_failures)
                else:
                    metrics["ocr_runtime_or_readability_limits"] += 1
            metrics["extraction_anchor_checks"] += anchor_checks
            metrics["extraction_anchor_failures"] += len(doc_failures)
            metrics["extraction_anchor_passes"] += max(0, anchor_checks - len(doc_failures))
            failures.extend(doc_failures)
            output["documents"].append({"http_status": uploaded.status_code, "type": response.get("type"),
                                         "status": response.get("status"), "fields": response.get("fields"),
                                         "warnings": response.get("warnings"), "ocr_recognized_lines": recognized_lines,
                                         "doc_failures": doc_failures})

        expected_errors = scenario["expected"].get("expected_upload_errors", 0)
        if expected_error_count != expected_errors:
            failures.append({"scenario_id": scenario_id, "stage": "upload_rejection_count", "expected": expected_errors,
                             "actual": expected_error_count})

        start = time.perf_counter()
        report_response = api.get(f"/api/cases/{case_id}/report", headers=headers)
        latencies["report"] .append((time.perf_counter() - start) * 1000)
        metrics["report_requests"] += 1
        if report_response.status_code != 200:
            raise RuntimeError(f"report_http_{report_response.status_code}:{report_response.text[:300]}")
        report = report_response.json()
        decision_failures = check_decision_expectations(scenario["expected"], report, scenario_id)
        failures.extend(decision_failures)
        metrics["decision_reports"] += 1
        metrics["decision_anchor_checks"] += sum(len(scenario["expected"].get(key, {})) if isinstance(scenario["expected"].get(key), dict) else len(scenario["expected"].get(key, []))
                                                  for key in ("requirements", "findings", "finding_contains", "question_contains", "requirement_contains", "coverage_gap_contains"))
        metrics["decision_anchor_checks"] += sum(key in scenario["expected"] for key in ("scope", "requirements_empty", "tatkaal_minimum", "tatkaal_eligibility_count"))
        metrics["decision_anchor_failures"] += len(decision_failures)

        start = time.perf_counter()
        chat_response = api.post(f"/api/cases/{case_id}/chat", headers=headers, json={"message": CHAT_PROMPT})
        latencies["chat"] .append((time.perf_counter() - start) * 1000)
        metrics["chat_requests"] += 1
        if chat_response.status_code != 200:
            raise RuntimeError(f"chat_http_{chat_response.status_code}:{chat_response.text[:300]}")
        chat = chat_response.json()
        if chat.get("mode") != "deterministic" or chat.get("experiment") is not None:
            failures.append({"scenario_id": scenario_id, "stage": "chat_mode", "expected": {"mode": "deterministic", "experiment": None},
                             "actual": {"mode": chat.get("mode"), "experiment": chat.get("experiment")}})
        if not isinstance(chat.get("answer"), str) or not chat["answer"]:
            failures.append({"scenario_id": scenario_id, "stage": "chat_answer", "expected": "nonempty", "actual": chat.get("answer")})
        output.update({"report_scope": report.get("scope"), "requirement_statuses": {item["purpose"]: item["status"] for item in report.get("requirements", [])},
                       "finding_kinds": [{key: finding.get(key) for key in ("field", "kind", "severity")} for finding in report.get("findings", [])],
                       "question_fields": [item.get("field") for item in report.get("questions", [])],
                       "chat_mode": chat.get("mode"), "chat_source_count": len(chat.get("source_ids", [])),
                       "scenario_failures": len(decision_failures)})
    except Exception as exc:  # Include exact local failure and continue the remaining workload.
        metrics["case_runtime_errors"] += 1
        failure = {"scenario_id": scenario_id, "stage": "runner_or_api", "expected": "successful local pipeline",
                   "actual": f"{type(exc).__name__}: {exc}"}
        failures.append(failure)
        output["error"] = failure["actual"]
    finally:
        if case_id and token:
            start = time.perf_counter()
            deleted = api.delete(f"/api/cases/{case_id}", headers={"Authorization": f"Bearer {token}"})
            latencies["case_delete"].append((time.perf_counter() - start) * 1000)
            metrics["case_delete_requests"] += 1
            if deleted.status_code != 204:
                failures.append({"scenario_id": scenario_id, "stage": "case_cleanup", "expected": 204,
                                 "actual": deleted.status_code})
    output["wall_ms"] = round((time.perf_counter() - case_start) * 1000, 3)
    return output


def summarize_latencies(latencies: dict[str, list[float]]) -> dict[str, Any]:
    result = {}
    for name, values in latencies.items():
        result[name] = {"count": len(values), "mean_ms": round(statistics.fmean(values), 3) if values else None,
                        "p50_ms": percentile(values, 0.5), "p95_ms": percentile(values, 0.95),
                        "max_ms": round(max(values), 3) if values else None}
    return result


def source_digest() -> str:
    digest = hashlib.sha256()
    for path in sorted((REPO_ROOT / "backend" / "app").glob("*.py")) + [Path(__file__), FIXTURE_PATH]:
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a local synthetic-only PatraPilot stress harness.")
    parser.add_argument("--count", type=int, choices=(100, 200, 500, 1500), default=100)
    parser.add_argument("--seed", type=int, default=20261129)
    parser.add_argument("--family", action="append", default=[], help="Run only this scenario family; repeat to select several.")
    parser.add_argument("--output-dir", type=Path,
                        default=REPO_ROOT.parent.parent / "work" / "patrapilot-stress-runs")
    args = parser.parse_args()
    if args.count < 1:
        raise SystemExit("--count must be positive.")

    metadata = load_fixture_metadata()
    workload = build_workload(args.count, args.seed, metadata, set(args.family) or None)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + f"-n{args.count}-s{args.seed}"
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    summary_path = output_dir / f"{run_id}.summary.json"
    cases_path = output_dir / f"{run_id}.cases.jsonl"
    if summary_path.exists() or cases_path.exists():
        raise SystemExit(f"Refusing to overwrite stress artifact for run {run_id}.")

    latencies: dict[str, list[float]] = Counter()  # type: ignore[assignment]
    latencies = {name: [] for name in ("case_create", "document_upload", "report", "chat", "case_delete")}
    metrics: Counter[str] = Counter()
    failures: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    started = time.perf_counter()
    started_at = datetime.now(timezone.utc).isoformat()
    with tempfile.TemporaryDirectory(prefix="patrapilot-stress-") as temp_dir:
        db_path = Path(temp_dir) / "isolated-stress.sqlite3"
        # The harness exercises extraction using only documents generated by
        # family_scenario()/materialize_document(). Permit that upload path on
        # this in-memory TestClient only. Do not set PATRA_PRIVACY_REVIEWED or
        # PATRA_REAL_DOCUMENTS_ENABLED: this is a test policy override, not a
        # production privacy approval. The normal gate remains covered by
        # test_upload_privacy_gate.py, and Vercel's stateless API stays deny-only.
        with patch.object(main_module, "production_mode", return_value=False), \
             patch.object(main_module, "real_document_uploads_enabled", return_value=True):
            app = create_app(db_path=db_path, today=lambda: FIXED_TODAY, provider=LocalChecklist(),
                             experiment=type("UnconfiguredExperiment", (), {"mode": "unconfigured"})())
        original_ocr = extraction_module._run_ocr
        ocr_capture: list[list[tuple[str, float]]] = []

        def capture_ocr(image: Any, engine: Any) -> list[tuple[str, float]]:
            lines = original_ocr(image, engine)
            ocr_capture.append(lines)
            return lines

        extraction_module._run_ocr = capture_ocr
        try:
            with TestClient(app) as api:
                health_response = api.get("/api/health")
                health_response.raise_for_status()
                health = health_response.json()
                if health.get("provider_mode") != "deterministic" or health.get("experiment_mode") != "unconfigured":
                    raise SystemExit("Safety preflight failed: provider must be deterministic and experiment must be unconfigured.")
                if health.get("local_expert_preview"):
                    raise SystemExit("Safety preflight failed: expert-preview mode must be disabled for this stress harness.")
                for row_index, scenario in enumerate(workload):
                    row = run_case(api, scenario, row_index, latencies, metrics, failures, ocr_capture)
                    rows.append(row)
                    with cases_path.open("a", encoding="utf-8", newline="\n") as handle:
                        handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        finally:
            extraction_module._run_ocr = original_ocr
    duration_ms = (time.perf_counter() - started) * 1000
    output = {
        "run_id": run_id,
        "runner_version": RUNNER_VERSION,
        "started_at": started_at,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "status": "complete" if not failures else "completed_with_failures",
        "synthetic_only": True,
        "upload_policy_override": "scoped to an isolated TestClient for generated synthetic fixtures; this does not represent privacy approval",
        "real_api_cost_usd": 0,
        "provider_mode": "deterministic",
        "experiment_mode": "unconfigured",
        "flagsmith_used": False,
        "holdout_used": False,
        "database": "temporary isolated SQLite, removed at process exit",
        "today": FIXED_TODAY.isoformat(),
        "seed": args.seed,
        "requested_cases": len(workload),
        "completed_cases": len(rows),
        "scenario_families": dict(Counter(row["family"] for row in rows)),
        "scenario_family_filter": args.family or None,
        "metrics": dict(metrics),
        "latencies": summarize_latencies(latencies),
        "wall_clock_ms": round(duration_ms, 3),
        "cases_per_second": round(len(rows) / (duration_ms / 1000), 3) if duration_ms else None,
        "extraction_anchor_failures": sum(1 for item in failures if str(item.get("stage", "")).startswith("extraction")),
        "decision_anchor_checks": metrics["decision_anchor_checks"],
        "decision_anchor_failures": metrics["decision_anchor_failures"],
        "failure_count": len(failures),
        "failures": failures,
        "fixture_metadata_sha256": hashlib.sha256(FIXTURE_PATH.read_bytes()).hexdigest(),
        "source_sha256": source_digest(),
        "knowledge_version": health.get("knowledge_version"),
        "fixture_metadata_file": FIXTURE_PATH.name,
        "cases_file": cases_path.name,
        "limitations": [
            "This checks extraction, structured checklist decisions, and deterministic consultation plumbing on invented fixtures only.",
            "It does not measure OCR quality unless the optional local OCR runtime is installed; image outcomes report local readiness.",
            "It does not measure hosted model quality, Flagsmith exposure, real document acceptance, applicant outcomes, or official processing behavior.",
            "Synthetic layout redraws are grounded in the public Passport Seva source registry but are not official forms or documents.",
        ],
    }
    summary_path.write_text(json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"run_id": run_id, "status": output["status"], "count": output["completed_cases"],
                      "failures": output["failure_count"], "wall_clock_ms": output["wall_clock_ms"],
                      "summary": str(summary_path), "cases": str(cases_path)}, ensure_ascii=False))
    if failures:
        for failure in failures[:30]:
            print(json.dumps(failure, ensure_ascii=False, sort_keys=True))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
