import base64
import json
import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

from backend.app.crypto_store import StorageSecurityError
from backend.app.storage import CaseNotFound, CaseStore


def test_multipart_parser_spool_threshold_stays_above_the_upload_limit():
    from starlette.formparsers import MultiPartParser

    from backend.app.main import MAX_UPLOAD_BYTES

    assert MultiPartParser.spool_max_size > MAX_UPLOAD_BYTES
    assert MultiPartParser.spool_max_size == MAX_UPLOAD_BYTES + 16 * 1024


def configure_key(monkeypatch, key_id="test-v1", value=b"P" * 32):
    monkeypatch.setenv("PATRA_CASE_ENCRYPTION_KEYS", json.dumps({
        key_id: base64.b64encode(value).decode("ascii")
    }))
    monkeypatch.setenv("PATRA_CASE_ENCRYPTION_ACTIVE_KEY_ID", key_id)


def test_payload_is_authenticated_encrypted_and_round_trips(tmp_path, monkeypatch):
    configure_key(monkeypatch)
    path = tmp_path / "cases.sqlite3"
    store = CaseStore(path)
    store.initialize()
    payload, token = store.create({"applicant_name": "Fictional Example"})

    with sqlite3.connect(path) as db:
        encoded = db.execute("SELECT payload FROM cases WHERE id = ?", (payload["id"],)).fetchone()[0]
    assert encoded.startswith("pp1.test-v1.")
    assert "Fictional Example" not in path.read_bytes().decode("latin-1")
    assert store.read(payload["id"], token)[0]["confirmed"]["applicant_name"] == "Fictional Example"

    store.update(payload["id"], token, lambda case: case["messages"].append({"content": "Fictional detail"}))
    assert store.read(payload["id"], token)[0]["messages"][0]["content"] == "Fictional detail"


def test_ciphertext_cannot_be_swapped_between_case_rows(tmp_path, monkeypatch):
    configure_key(monkeypatch)
    path = tmp_path / "cases.sqlite3"
    store = CaseStore(path)
    store.initialize()
    first, first_token = store.create({"applicant_name": "Fiction One"})
    second, second_token = store.create({"applicant_name": "Fiction Two"})
    with sqlite3.connect(path) as db:
        first_envelope = db.execute("SELECT payload FROM cases WHERE id = ?", (first["id"],)).fetchone()[0]
        db.execute("UPDATE cases SET payload = ? WHERE id = ?", (first_envelope, second["id"]))
    with pytest.raises(StorageSecurityError):
        store.read(second["id"], second_token)
    assert store.read(first["id"], first_token)[0]["confirmed"]["applicant_name"] == "Fiction One"


def test_wrong_key_fails_closed(tmp_path, monkeypatch):
    configure_key(monkeypatch, value=b"A" * 32)
    path = tmp_path / "cases.sqlite3"
    first = CaseStore(path)
    first.initialize()
    payload, token = first.create({"applicant_name": "Fictional Example"})

    configure_key(monkeypatch, value=b"B" * 32)
    second = CaseStore(path)
    second.initialize()
    with pytest.raises(StorageSecurityError):
        second.read(payload["id"], token)


def test_staged_key_rotation_reencrypts_case_on_update(tmp_path, monkeypatch):
    configure_key(monkeypatch, "test-v1", b"A" * 32)
    path = tmp_path / "cases.sqlite3"
    first = CaseStore(path)
    first.initialize()
    payload, token = first.create({"applicant_name": "Fictional Example"})

    keyring = {
        "test-v1": base64.b64encode(b"A" * 32).decode("ascii"),
        "test-v2": base64.b64encode(b"B" * 32).decode("ascii"),
    }
    monkeypatch.setenv("PATRA_CASE_ENCRYPTION_KEYS", json.dumps(keyring))
    monkeypatch.setenv("PATRA_CASE_ENCRYPTION_ACTIVE_KEY_ID", "test-v2")
    rotated = CaseStore(path)
    rotated.initialize()

    recovered, version = rotated.read(payload["id"], token)
    assert recovered["confirmed"]["applicant_name"] == "Fictional Example"
    assert version == 0
    rotated.update(payload["id"], token,
                   lambda case: case["messages"].append({"content": "Synthetic rotation check"}), version)

    with sqlite3.connect(path) as db:
        encoded = db.execute("SELECT payload FROM cases WHERE id = ?", (payload["id"],)).fetchone()[0]
    assert encoded.startswith("pp1.test-v2.")
    assert "Fictional Example" not in path.read_bytes().decode("latin-1")
    assert rotated.read(payload["id"], token)[0]["messages"][0]["content"] == "Synthetic rotation check"


def test_legacy_plaintext_rows_are_migrated_and_recoverable(tmp_path, monkeypatch):
    configure_key(monkeypatch)
    path = tmp_path / "legacy.sqlite3"
    case_id = "legacy-case"
    token = "legacy-token"
    payload = {"id": case_id, "confirmed": {"applicant_name": "Synthetic Only"}, "documents": [],
               "messages": [], "experience_rating": None, "synthetic_fixture": True,
               "experiment_enrollment": False}
    with sqlite3.connect(path) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TABLE cases (id TEXT PRIMARY KEY, token_hash TEXT NOT NULL, version INTEGER NOT NULL, payload TEXT NOT NULL)")
        from backend.app.storage import token_hash
        db.execute("INSERT INTO cases VALUES (?, ?, 0, ?)", (case_id, token_hash(token), json.dumps(payload)))

    store = CaseStore(path)
    store.initialize()
    recovered, _ = store.read(case_id, token)
    assert recovered["confirmed"]["applicant_name"] == "Synthetic Only"
    with sqlite3.connect(path) as db:
        encoded = db.execute("SELECT payload FROM cases WHERE id = ?", (case_id,)).fetchone()[0]
    assert encoded.startswith("pp1.test-v1.")
    assert "Synthetic Only" not in path.read_bytes().decode("latin-1")


def test_expired_case_is_deleted_and_unavailable(tmp_path, monkeypatch):
    configure_key(monkeypatch)
    path = tmp_path / "cases.sqlite3"
    store = CaseStore(path, retention_days=1)
    store.initialize()
    payload, token = store.create({"applicant_name": "Temporary Fiction"})
    with sqlite3.connect(path) as db:
        db.execute("UPDATE cases SET expires_at = '2000-01-01T00:00:00+00:00' WHERE id = ?", (payload["id"],))
    with pytest.raises(CaseNotFound):
        store.read(payload["id"], token)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT 1 FROM cases WHERE id = ?", (payload["id"],)).fetchone() is None
    wal = path.with_name(path.name + "-wal")
    assert not wal.exists() or wal.stat().st_size == 0


def test_running_app_sweeps_expired_cases_without_requiring_restart(tmp_path, monkeypatch):
    configure_key(monkeypatch)
    monkeypatch.setenv("PATRA_ENV", "development")
    monkeypatch.setattr("backend.app.main.CASE_EXPIRY_SWEEP_INTERVAL_SECONDS", 0.02)
    path = tmp_path / "sweeper.sqlite3"
    from backend.app.main import create_app

    with TestClient(create_app(path)) as api:
        created = api.post("/api/cases", json={})
        assert created.status_code == 201
        case_id = created.json()["id"]
        token = created.json()["token"]
        with sqlite3.connect(path) as db:
            db.execute("UPDATE cases SET expires_at = '2000-01-01T00:00:00+00:00' WHERE id = ?", (case_id,))

        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            with sqlite3.connect(path) as db:
                exists = db.execute("SELECT 1 FROM cases WHERE id = ?", (case_id,)).fetchone() is not None
            if not exists:
                break
            time.sleep(0.01)

        assert not exists
        response = api.get(f"/api/cases/{case_id}", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 404


def test_production_requires_managed_encryption_key(tmp_path, monkeypatch):
    monkeypatch.delenv("PATRA_CASE_ENCRYPTION_KEYS", raising=False)
    monkeypatch.delenv("PATRA_CASE_ENCRYPTION_ACTIVE_KEY_ID", raising=False)
    with pytest.raises(StorageSecurityError, match="Production requires"):
        CaseStore(tmp_path / "production.sqlite3", production=True).initialize()

