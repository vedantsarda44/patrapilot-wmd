"""Check that public Passport Seva reference PDFs are not read as applicant evidence.

The report intentionally records field names only; it never prints extracted values.
This is a parser-safety probe, not an accuracy or policy-coverage measurement.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.extraction import ExtractionError, extract  # noqa: E402


def audit(source_dir: Path) -> dict[str, Any]:
    files: list[dict[str, Any]] = []
    for path in sorted(source_dir.glob("*.pdf")):
        data = path.read_bytes()
        record: dict[str, Any] = {
            "file": path.name,
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
        }
        try:
            result = extract(data)
        except ExtractionError as exc:
            record.update(status="rejected", reason=str(exc))
        else:
            record.update(
                status=result["status"],
                document_type=result["type"],
                field_names=sorted(result["fields"]),
                warning_count=len(result["warnings"]),
                reference_guarded=any(
                    "No applicant fields were extracted" in warning
                    for warning in result["warnings"]
                ),
            )
        files.append(record)
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_dir": str(source_dir.relative_to(ROOT)),
        "file_count": len(files),
        "field_values_included": False,
        "scope": "Parser-safety probe over locally archived official reference PDFs only.",
        "limitations": [
            "Does not test applicant documents, OCR quality, case guidance, passport-office acceptance, or accuracy.",
            "PDFs over the configured page limit are recorded as rejected rather than partially evaluated.",
        ],
        "files": files,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional JSON report destination; defaults to stdout.",
    )
    args = parser.parse_args()
    report = audit(ROOT / "knowledge" / "raw_sources")
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
