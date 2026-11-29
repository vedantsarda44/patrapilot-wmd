from datetime import date, timedelta

import pymupdf


def fictional_pdf(title: str, fields: list[tuple[str, str]]) -> bytes:
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((52, 64), "FICTIONAL TRAINING SPECIMEN - NOT FOR OFFICIAL USE", fontsize=10)
        page.insert_text((52, 104), title, fontsize=16)
        for i, (label, value) in enumerate(fields):
            page.insert_text((52, 142 + i * 22), f"{label}: {value}", fontsize=11)
        return doc.tobytes()


def demo_documents(today: date):
    applicant = ("Applicant Name", "Devika Fictional")
    birthplace = ("Place of Birth", "Pune, Maharashtra")
    return [
        fictional_pdf("PASSPORT APPLICATION FORM", [
            applicant,
            ("Date of Birth", "2001-04-19"),
            birthplace,
            ("Present Address", "10 Sample Lane, Example Nagar"),
            ("PIN", "411001"),
            ("Application Type", "Fresh"),
            ("Scheme", "Normal"),
            ("Appointment Date", (today + timedelta(days=1)).isoformat()),
            ("Appointment Location", "Sample PSK"),
        ]),
        fictional_pdf("MATRICULATION CERTIFICATE", [applicant, ("Date of Birth", "2001-04-20"), birthplace]),
    ]
