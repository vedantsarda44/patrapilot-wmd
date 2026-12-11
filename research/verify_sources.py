#!/usr/bin/env python3
"""Audit PatraPilot's official source registry and activated source references.

Uses only the Python standard library and never accesses the network. Run from
any working directory with ``python path/to/verify_sources.py``.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlsplit


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_DIR = PACKAGE_ROOT / "knowledge"
SOURCE_ID_RE = re.compile(r"^GOV-\d{2}$")
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
OFFICIAL_HOST_SUFFIXES = (".gov.in", ".nic.in")
KNOWN_ARCHIVE_STATUSES = {"archived", "metadata_only", "not_archived_fetch_timeout"}


class Audit:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.infos: list[str] = []
        self.archive_checks = 0
        self.snapshot_checks = 0
        self.transcription_checks = 0
        self.unarchived: list[str] = []

    def error(self, message: str) -> None:
        self.errors.append(message)

    def info(self, message: str) -> None:
        self.infos.append(message)


def load_json(audit: Audit, path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        audit.error(f"required file is missing: {path.relative_to(PACKAGE_ROOT)}")
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        audit.error(f"cannot read {path.relative_to(PACKAGE_ROOT)}: {exc}")
    return None


def is_official_https_url(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        parsed = urlsplit(value.strip())
        host = (parsed.hostname or "").lower().rstrip(".")
    except ValueError:
        return False
    return (
        parsed.scheme.lower() == "https"
        and bool(host)
        and parsed.username is None
        and parsed.password is None
        and (host.endswith(OFFICIAL_HOST_SUFFIXES) or host in {"gov.in", "nic.in"})
    )


def validate_registry(audit: Audit, sources: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(sources, list):
        audit.error("knowledge/sources.json must contain a JSON array")
        return {}

    by_id: dict[str, dict[str, Any]] = {}
    for index, source in enumerate(sources):
        label = f"sources.json[{index}]"
        if not isinstance(source, dict):
            audit.error(f"{label} must be an object")
            continue

        source_id = source.get("id")
        if not isinstance(source_id, str) or not SOURCE_ID_RE.fullmatch(source_id):
            audit.error(f"{label} has invalid official source ID {source_id!r}; expected GOV-NN")
        elif source_id in by_id:
            audit.error(f"duplicate official source ID: {source_id}")
        else:
            by_id[source_id] = source

        if source.get("verification") != "verified":
            audit.error(f"{label} ({source_id}) is not marked verified")
        for field in ("title", "authority", "locator", "verification_note"):
            if not isinstance(source.get(field), str) or not source[field].strip():
                audit.error(f"{label} ({source_id}) is missing a non-empty {field}")

        urls = [("url", source.get("url"))]
        alternates = source.get("alternate_urls", [])
        if not isinstance(alternates, list):
            audit.error(f"{label} ({source_id}) alternate_urls must be an array")
            alternates = []
        urls.extend((f"alternate_urls[{i}]", url) for i, url in enumerate(alternates))
        for field, url in urls:
            if not is_official_https_url(url):
                audit.error(
                    f"{label} ({source_id}) has a non-HTTPS or non-government {field}: {url!r}"
                )

    return by_id


def local_archive_paths(source: dict[str, Any]) -> list[tuple[str, Any]]:
    return [
        (field, source.get(field))
        for field in ("archive_path", "mirror_archive_path")
        if field in source
    ]


def validate_archives(audit: Audit, by_id: dict[str, dict[str, Any]]) -> None:
    for source_id, source in by_id.items():
        status = source.get("archive_status")
        paths = local_archive_paths(source)
        sha256 = source.get("sha256")

        if status is not None and status not in KNOWN_ARCHIVE_STATUSES:
            audit.error(f"{source_id} has unknown archive_status {status!r}")

        declared_paths = [(field, value) for field, value in paths if value is not None]
        if any(not isinstance(value, str) or not value.strip() for _, value in declared_paths):
            audit.error(f"{source_id} has an invalid local archive path")
            continue

        if not declared_paths:
            if status == "archived":
                audit.error(f"{source_id} says archived but has no archive_path metadata")
                continue
            if sha256 is not None:
                audit.error(f"{source_id} has SHA-256 metadata but no local archive path")
                continue
            reason = status or "archive status not supplied"
            line = f"{source_id}: verified but unarchived ({reason})"
            audit.unarchived.append(line)
            audit.info(line)
            continue

        if not isinstance(sha256, str) or not SHA256_RE.fullmatch(sha256):
            audit.error(f"{source_id} declares a local archive but has no valid SHA-256")
            continue

        for field, relative_path in declared_paths:
            artifact = (PACKAGE_ROOT / relative_path).resolve()
            try:
                artifact.relative_to(PACKAGE_ROOT)
            except ValueError:
                audit.error(f"{source_id} {field} escapes the PatraPilot package: {relative_path}")
                continue
            if not artifact.is_file():
                audit.error(
                    f"packaging corruption: {source_id} declares {field} but the artifact is missing: {relative_path}"
                )
                continue
            digest = hashlib.sha256()
            try:
                with artifact.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(chunk)
            except OSError as exc:
                audit.error(f"cannot read archived artifact for {source_id} ({relative_path}): {exc}")
                continue

            audit.archive_checks += 1
            actual = digest.hexdigest()
            if actual.lower() != sha256.lower():
                audit.error(
                    f"packaging corruption: {source_id} {field} SHA-256 mismatch "
                    f"(expected {sha256}, got {actual})"
                )
            else:
                audit.info(f"{source_id}: {field} SHA-256 verified ({relative_path})")


def validate_page_snapshots(audit: Audit, by_id: dict[str, dict[str, Any]]) -> None:
    for source_id, source in by_id.items():
        relative_path = source.get("page_snapshot_path")
        expected = source.get("page_snapshot_sha256")
        if relative_path is None and expected is None:
            continue
        if not isinstance(relative_path, str) or not relative_path.strip():
            audit.error(f"{source_id} has a page snapshot hash but no valid page_snapshot_path")
            continue
        if not isinstance(expected, str) or not SHA256_RE.fullmatch(expected):
            audit.error(f"{source_id} page snapshot has no valid SHA-256")
            continue

        artifact = (PACKAGE_ROOT / relative_path).resolve()
        try:
            artifact.relative_to(PACKAGE_ROOT)
        except ValueError:
            audit.error(f"{source_id} page snapshot escapes the PatraPilot package: {relative_path}")
            continue
        if not artifact.is_file():
            audit.error(f"packaging corruption: {source_id} page snapshot is missing: {relative_path}")
            continue
        digest = hashlib.sha256()
        try:
            with artifact.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
        except OSError as exc:
            audit.error(f"cannot read page snapshot for {source_id} ({relative_path}): {exc}")
            continue

        audit.snapshot_checks += 1
        actual = digest.hexdigest()
        if actual.lower() != expected.lower():
            audit.error(
                f"packaging corruption: {source_id} page snapshot SHA-256 mismatch "
                f"(expected {expected}, got {actual})"
            )
        else:
            audit.info(f"{source_id}: page snapshot SHA-256 verified ({relative_path})")


def validate_branch_transcriptions(audit: Audit, by_id: dict[str, dict[str, Any]]) -> None:
    """Verify separately labeled manual transcriptions of dynamic branch outputs."""
    for source_id, source in by_id.items():
        relative_path = source.get("branch_transcription_path")
        expected = source.get("branch_transcription_sha256")
        if relative_path is None and expected is None:
            continue
        if not isinstance(relative_path, str) or not relative_path.strip():
            audit.error(f"{source_id} has a branch transcription hash but no valid branch_transcription_path")
            continue
        if not isinstance(expected, str) or not SHA256_RE.fullmatch(expected):
            audit.error(f"{source_id} branch transcription has no valid SHA-256")
            continue

        artifact = (PACKAGE_ROOT / relative_path).resolve()
        try:
            artifact.relative_to(PACKAGE_ROOT)
        except ValueError:
            audit.error(f"{source_id} branch transcription escapes the PatraPilot package: {relative_path}")
            continue
        if not artifact.is_file():
            audit.error(f"packaging corruption: {source_id} branch transcription is missing: {relative_path}")
            continue
        digest = hashlib.sha256()
        try:
            with artifact.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
        except OSError as exc:
            audit.error(f"cannot read branch transcription for {source_id} ({relative_path}): {exc}")
            continue

        audit.transcription_checks += 1
        actual = digest.hexdigest()
        if actual.lower() != expected.lower():
            audit.error(
                f"packaging corruption: {source_id} branch transcription SHA-256 mismatch "
                f"(expected {expected}, got {actual})"
            )
        else:
            audit.info(f"{source_id}: branch transcription SHA-256 verified ({relative_path})")


def iter_source_refs(value: Any, path: str = "$") -> Iterable[tuple[str, Any]]:
    """Yield every source_ids entry, including nested active requirement fields."""
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path.rstrip()}.{key}"
            if key == "source_ids":
                yield child_path, child
            else:
                yield from iter_source_refs(child, child_path)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from iter_source_refs(child, f"{path.rstrip()}[{index}]")


def validate_references(
    audit: Audit, by_id: dict[str, dict[str, Any]], filename: str, data: Any
) -> None:
    if not isinstance(data, (dict, list)):
        audit.error(f"knowledge/{filename} must contain a JSON object or array")
        return

    refs = list(iter_source_refs(data))
    if not refs:
        audit.error(f"knowledge/{filename} contains no source_ids references")
        return

    checked = 0
    for location, values in refs:
        if not isinstance(values, list) or not values:
            audit.error(f"knowledge/{filename} {location} must be a non-empty array")
            continue
        for source_id in values:
            checked += 1
            source = by_id.get(source_id) if isinstance(source_id, str) else None
            if source is None:
                audit.error(
                    f"knowledge/{filename} {location} references unknown source ID {source_id!r}"
                )
            elif source.get("verification") != "verified":
                audit.error(
                    f"knowledge/{filename} {location} references unverified source {source_id}"
                )
    audit.info(f"knowledge/{filename}: checked {checked} source references")


def main() -> int:
    audit = Audit()
    sources = load_json(audit, KNOWLEDGE_DIR / "sources.json")
    requirements = load_json(audit, KNOWLEDGE_DIR / "requirements.json")
    tatkaal = load_json(audit, KNOWLEDGE_DIR / "tatkaal.json")
    minor_edges = load_json(audit, KNOWLEDGE_DIR / "minor_edges.json")
    reissue_edges = load_json(audit, KNOWLEDGE_DIR / "reissue_edges.json")
    reissue_particular_routes = load_json(audit, KNOWLEDGE_DIR / "reissue_particular_routes.json")
    objections = load_json(audit, KNOWLEDGE_DIR / "objections.json")
    name_change_routes = load_json(audit, KNOWLEDGE_DIR / "name_change_routes.json")
    coverage = load_json(audit, KNOWLEDGE_DIR / "coverage.json")

    by_id = validate_registry(audit, sources)
    validate_archives(audit, by_id)
    validate_page_snapshots(audit, by_id)
    validate_branch_transcriptions(audit, by_id)
    validate_references(audit, by_id, "requirements.json", requirements)
    validate_references(audit, by_id, "tatkaal.json", tatkaal)
    validate_references(audit, by_id, "minor_edges.json", minor_edges)
    validate_references(audit, by_id, "reissue_edges.json", reissue_edges)
    validate_references(audit, by_id, "reissue_particular_routes.json", reissue_particular_routes)
    validate_references(audit, by_id, "objections.json", objections)
    validate_references(audit, by_id, "name_change_routes.json", name_change_routes)
    validate_references(audit, by_id, "coverage.json", coverage)

    for message in audit.infos:
        print(f"INFO: {message}")
    for message in audit.errors:
        print(f"ERROR: {message}")

    print(
        f"Audit: {len(by_id)} official source IDs; {audit.archive_checks} local archive "
        f"SHA-256 checks, {audit.snapshot_checks} page snapshot hash checks, and "
        f"{audit.transcription_checks} branch transcription hash checks; "
        f"{len(audit.unarchived)} verified-but-unarchived sources; "
        f"{len(audit.errors)} errors."
    )
    if audit.errors:
        return 1
    print("Source integrity audit passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
