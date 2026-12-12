import base64
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.app import main as main_module
from backend.app.main import UPLOAD_NOTICE_VERSION, create_app


@pytest.mark.parametrize(
    ("real_documents", "privacy_reviewed"),
    [(None, None), ("1", None), (None, "1")],
    ids=["default-development", "missing-privacy-review", "missing-upload-enable"],
)
def test_development_uploads_fail_closed_before_multipart_parsing(
        tmp_path, monkeypatch, real_documents, privacy_reviewed):
    monkeypatch.setenv("PATRA_ENV", "development")
    monkeypatch.delenv("PATRA_REAL_DOCUMENTS_ENABLED", raising=False)
    monkeypatch.delenv("PATRA_PRIVACY_REVIEWED", raising=False)
    if real_documents is not None:
        monkeypatch.setenv("PATRA_REAL_DOCUMENTS_ENABLED", real_documents)
    if privacy_reviewed is not None:
        monkeypatch.setenv("PATRA_PRIVACY_REVIEWED", privacy_reviewed)

    app = create_app(tmp_path / "development.sqlite3",
                     experiment=SimpleNamespace(mode="unconfigured"))
    with TestClient(app) as client:
        health = client.get("/api/health").json()
        assert health["synthetic_only_uploads"] is True
        assert health["public_preview_read_only"] is False

        for synthetic in (False, True):
            created = client.post("/api/cases", json={"synthetic": synthetic})
            assert created.status_code == 201, created.text
            case = created.json()
            response = client.post(
                f"/api/cases/{case['id']}/documents",
                headers={
                    "Authorization": f"Bearer {case['token']}",
                    "Content-Type": "multipart/form-data",
                },
                content=b"not a valid multipart body",
            )
            assert response.status_code == 403
            detail = response.json()["detail"]
            assert "document uploads are disabled" in detail.casefold()
            assert "patra_real_documents_enabled=1" in detail.casefold()
            assert "patra_privacy_reviewed=1" in detail.casefold()


def test_development_uploads_are_enabled_only_when_both_flags_are_set(
        tmp_path, monkeypatch):
    monkeypatch.setenv("PATRA_ENV", "development")
    monkeypatch.setenv("PATRA_REAL_DOCUMENTS_ENABLED", "1")
    monkeypatch.setenv("PATRA_PRIVACY_REVIEWED", "1")

    def extract_fictional_sample(data, document_type):
        assert data == b"fictional test document"
        return {"type": document_type or "application", "fields": {}, "text": "Fictional sample"}

    monkeypatch.setattr(main_module, "extract", extract_fictional_sample)
    app = create_app(tmp_path / "enabled-development.sqlite3",
                     experiment=SimpleNamespace(mode="unconfigured"))
    with TestClient(app) as client:
        health = client.get("/api/health").json()
        assert health["synthetic_only_uploads"] is False

        created = client.post("/api/cases", json={})
        assert created.status_code == 201, created.text
        case = created.json()
        response = client.post(
            f"/api/cases/{case['id']}/documents",
            headers={"Authorization": f"Bearer {case['token']}"},
            data={
                "upload_notice_acknowledged": "true",
                "upload_notice_version": UPLOAD_NOTICE_VERSION,
            },
            files={"file": ("fictional.pdf", b"fictional test document", "application/pdf")},
        )
        assert response.status_code == 201, response.text
        assert response.json()["text"] == "Fictional sample"


def test_public_preview_keeps_its_read_only_upload_response(tmp_path, monkeypatch):
    monkeypatch.setenv("PATRA_ENV", "production")
    monkeypatch.setenv("PATRA_CASE_ENCRYPTION_KEYS", json.dumps({
        "preview-test": base64.b64encode(b"P" * 32).decode("ascii")
    }))
    monkeypatch.setenv("PATRA_CASE_ENCRYPTION_ACTIVE_KEY_ID", "preview-test")
    monkeypatch.delenv("PATRA_REAL_DOCUMENTS_ENABLED", raising=False)
    monkeypatch.delenv("PATRA_PRIVACY_REVIEWED", raising=False)

    app = create_app(tmp_path / "public-preview.sqlite3",
                     experiment=SimpleNamespace(mode="unconfigured"))
    with TestClient(app) as client:
        health = client.get("/api/health").json()
        assert health["synthetic_only_uploads"] is True
        assert health["public_preview_read_only"] is True

        demo = client.post("/api/demo").json()
        response = client.post(
            f"/api/cases/{demo['id']}/documents",
            headers={
                "Authorization": f"Bearer {demo['token']}",
                "Content-Type": "multipart/form-data",
            },
            content=b"not a valid multipart body",
        )
        assert response.status_code == 403
        assert "uploads are disabled" in response.json()["detail"].casefold()
