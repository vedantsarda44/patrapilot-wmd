import hashlib
import json
import secrets
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4


class CaseNotFound(Exception):
    pass


class CaseChanged(Exception):
    pass


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class CaseStore:
    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.execute("""
                CREATE TABLE IF NOT EXISTS cases (
                    id TEXT PRIMARY KEY, token_hash TEXT NOT NULL,
                    version INTEGER NOT NULL, payload TEXT NOT NULL
                )
            """)

    def create(self, fields: dict, *, synthetic: bool = False, enroll_experiment: bool = False):
        case_id = uuid4().hex
        token = secrets.token_urlsafe(32)
        payload = {"id": case_id, "confirmed": fields, "documents": [], "messages": [],
                   "experience_rating": None,
                   "synthetic_fixture": synthetic, "experiment_enrollment": enroll_experiment}
        with self.connection() as db:
            db.execute("INSERT INTO cases VALUES (?, ?, 0, ?)",
                       (case_id, token_hash(token), json.dumps(payload)))
        return payload, token

    def _row(self, db, case_id: str, token: str):
        row = db.execute("SELECT version, payload, token_hash FROM cases WHERE id = ?", (case_id,)).fetchone()
        if row is None or not secrets.compare_digest(row["token_hash"], token_hash(token)):
            raise CaseNotFound
        return row

    def read(self, case_id: str, token: str):
        with self.connection() as db:
            row = self._row(db, case_id, token)
            return json.loads(row["payload"]), row["version"]

    def update(self, case_id: str, token: str, operation, version: int | None = None):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = self._row(db, case_id, token)
            if version is not None and version != row["version"]:
                raise CaseChanged
            payload = json.loads(row["payload"])
            operation(payload)
            db.execute("UPDATE cases SET payload = ?, version = version + 1 WHERE id = ?",
                       (json.dumps(payload), case_id))
        return payload

    def delete(self, case_id: str, token: str):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            self._row(db, case_id, token)
            db.execute("DELETE FROM cases WHERE id = ?", (case_id,))
