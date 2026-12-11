import hashlib
import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from .crypto_store import PayloadKeyring, StorageSecurityError


class CaseNotFound(Exception):
    pass


class CaseExpired(CaseNotFound):
    pass


class CaseChanged(Exception):
    pass


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class CaseStore:
    def __init__(self, path: Path, *, production: bool = False, retention_days: int = 30):
        if isinstance(retention_days, bool) or not 1 <= retention_days <= 365:
            raise ValueError("Case retention must be from 1 to 365 days.")
        self.path = path
        self.production = production
        self.retention_days = retention_days
        self.keyring: PayloadKeyring | None = None

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA secure_delete = ON")
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def _now():
        return datetime.now(timezone.utc)

    def _expiry(self):
        return (self._now() + timedelta(days=self.retention_days)).isoformat(timespec="seconds")

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.keyring = PayloadKeyring.from_environment(self.path, production=self.production)
        with self.connection() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.execute("""
                CREATE TABLE IF NOT EXISTS cases (
                    id TEXT PRIMARY KEY, token_hash TEXT NOT NULL,
                    version INTEGER NOT NULL, payload TEXT NOT NULL,
                    expires_at TEXT NOT NULL DEFAULT ''
                )
            """)
            columns = {row["name"] for row in db.execute("PRAGMA table_info(cases)")}
            if "expires_at" not in columns:
                db.execute("ALTER TABLE cases ADD COLUMN expires_at TEXT NOT NULL DEFAULT ''")
                db.execute("UPDATE cases SET expires_at = ? WHERE expires_at = ''", (self._expiry(),))
        self._migrate_legacy_payloads()
        self.cleanup_expired()

    def _migrate_legacy_payloads(self):
        if self.keyring is None:
            raise StorageSecurityError("Case storage has not been initialized.")
        migrated = False
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute("SELECT id, payload FROM cases WHERE payload NOT LIKE 'pp1.%'").fetchall()
            for row in rows:
                try:
                    payload = json.loads(row["payload"])
                except (TypeError, json.JSONDecodeError) as exc:
                    raise StorageSecurityError("A legacy case row is invalid; refusing to migrate it.") from exc
                if not isinstance(payload, dict) or payload.get("id") != row["id"]:
                    raise StorageSecurityError("A legacy case row has an invalid identity; refusing to migrate it.")
                db.execute("UPDATE cases SET payload = ? WHERE id = ?",
                           (self.keyring.encrypt(row["id"], payload), row["id"]))
                migrated = True
        if migrated:
            # Checkpoint old plaintext pages from WAL and compact the main database.
            self._checkpoint(truncate=True)
            with self.connection() as db:
                db.execute("VACUUM")
            self._checkpoint(truncate=True)

    def _checkpoint(self, *, truncate: bool = False):
        db = sqlite3.connect(self.path, timeout=5)
        try:
            db.execute(f"PRAGMA wal_checkpoint({'TRUNCATE' if truncate else 'FULL'})")
        finally:
            db.close()

    def checkpoint(self):
        """Best-effort truncate checkpoint after deletion of case material."""
        self._checkpoint(truncate=True)

    def cleanup_expired(self) -> int:
        now = self._now().isoformat(timespec="seconds")
        with self.connection() as db:
            result = db.execute("DELETE FROM cases WHERE expires_at != '' AND expires_at <= ?", (now,))
            removed = result.rowcount
        if removed:
            self._checkpoint(truncate=True)
        return removed

    def create(self, fields: dict, *, synthetic: bool = False, enroll_experiment: bool = False):
        if self.keyring is None:
            raise StorageSecurityError("Case storage has not been initialized.")
        case_id = uuid4().hex
        token = secrets.token_urlsafe(32)
        payload = {"id": case_id, "confirmed": fields, "documents": [], "messages": [],
                   "experience_rating": None,
                   "synthetic_fixture": synthetic, "experiment_enrollment": enroll_experiment}
        expires_at = self._expiry()
        encrypted = self.keyring.encrypt(case_id, payload)
        with self.connection() as db:
            db.execute("INSERT INTO cases (id, token_hash, version, payload, expires_at) VALUES (?, ?, 0, ?, ?)",
                       (case_id, token_hash(token), encrypted, expires_at))
        return payload, token

    def _row(self, db, case_id: str, token: str):
        row = db.execute("SELECT version, payload, token_hash, expires_at FROM cases WHERE id = ?", (case_id,)).fetchone()
        if row is None or not secrets.compare_digest(row["token_hash"], token_hash(token)):
            raise CaseNotFound
        if row["expires_at"] and row["expires_at"] <= self._now().isoformat(timespec="seconds"):
            db.execute("DELETE FROM cases WHERE id = ?", (case_id,))
            db.commit()
            raise CaseExpired
        db.execute("UPDATE cases SET expires_at = ? WHERE id = ?", (self._expiry(), case_id))
        return row

    def _decode(self, case_id: str, envelope: str):
        if self.keyring is None:
            raise StorageSecurityError("Case storage has not been initialized.")
        if not envelope.startswith("pp1."):
            raise StorageSecurityError("Plaintext case data was found after initialization.")
        return self.keyring.decrypt(case_id, envelope)

    def read(self, case_id: str, token: str):
        try:
            with self.connection() as db:
                row = self._row(db, case_id, token)
                return self._decode(case_id, row["payload"]), row["version"]
        except CaseExpired as exc:
            self._checkpoint(truncate=True)
            raise CaseNotFound from exc

    def update(self, case_id: str, token: str, operation, version: int | None = None):
        if self.keyring is None:
            raise StorageSecurityError("Case storage has not been initialized.")
        try:
            with self.connection() as db:
                db.execute("BEGIN IMMEDIATE")
                row = self._row(db, case_id, token)
                if version is not None and version != row["version"]:
                    raise CaseChanged
                payload = self._decode(case_id, row["payload"])
                operation(payload)
                db.execute("UPDATE cases SET payload = ?, version = version + 1, expires_at = ? WHERE id = ?",
                           (self.keyring.encrypt(case_id, payload), self._expiry(), case_id))
        except CaseExpired as exc:
            self._checkpoint(truncate=True)
            raise CaseNotFound from exc
        return payload

    def delete(self, case_id: str, token: str):
        try:
            with self.connection() as db:
                db.execute("BEGIN IMMEDIATE")
                self._row(db, case_id, token)
                db.execute("DELETE FROM cases WHERE id = ?", (case_id,))
        except CaseExpired as exc:
            self._checkpoint(truncate=True)
            raise CaseNotFound from exc
        self._checkpoint(truncate=True)
