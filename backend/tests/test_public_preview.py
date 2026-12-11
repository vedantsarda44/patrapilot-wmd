import base64
import json
import sqlite3
from datetime import date
from types import SimpleNamespace

from fastapi.testclient import TestClient

from backend.app.main import create_app


def configure_public_preview(monkeypatch):
    monkeypatch.setenv("PATRA_ENV", "production")
    monkeypatch.setenv("PATRA_CASE_ENCRYPTION_KEYS", json.dumps({
        "preview-test": base64.b64encode(b"P" * 32).decode("ascii")
    }))
    monkeypatch.setenv("PATRA_CASE_ENCRYPTION_ACTIVE_KEY_ID", "preview-test")
    monkeypatch.delenv("PATRA_REAL_DOCUMENTS_ENABLED", raising=False)
    monkeypatch.delenv("PATRA_PRIVACY_REVIEWED", raising=False)


def test_public_preview_keeps_general_chat_and_demo_usable_and_blocks_writes_pre_parse(tmp_path, monkeypatch):
    configure_public_preview(monkeypatch)
    provider_calls = []

    class HostedProvider:
        mode = "gemini"
        hosted = True

        def consult(self, *_args):
            provider_calls.append(True)
            raise AssertionError("Public preview chat must stay local.")

    database = tmp_path / "public-preview.sqlite3"
    app = create_app(database, today=lambda: date(2026, 12, 12), provider=HostedProvider(),
                     experiment=SimpleNamespace(mode="unconfigured"))
    with TestClient(app) as api:
        health = api.get("/api/health")
        assert health.status_code == 200
        assert health.json()["public_preview_read_only"] is True

        # Invalid JSON still receives the preview policy response, proving the
        # create route did not parse the request into a CaseCreate first.
        create = api.post("/api/cases", content=b"{not json", headers={"Content-Type": "application/json"})
        assert create.status_code == 403
        assert "case creation is disabled" in create.json()["detail"].casefold()
        with sqlite3.connect(database) as connection:
            assert connection.execute("SELECT COUNT(*) FROM cases").fetchone()[0] == 0

        general = api.post("/api/general-chat", json={
            "message": "My Aadhaar is 123456789012. What does Non-ECR status mean?"
        })
        assert general.status_code == 200, general.text
        assert "Non-ECR" in general.json()["answer"]
        assert "123456789012" not in general.json()["answer"]
        assert general.json()["sources"]
        with sqlite3.connect(database) as connection:
            assert connection.execute("SELECT COUNT(*) FROM cases").fetchone()[0] == 0

        demo = api.post("/api/demo")
        assert demo.status_code == 201, demo.text
        case = demo.json()
        assert case["is_demo"] is True
        assert [document["type"] for document in case["documents"]] == [
            "application", "matriculation_certificate"
        ]
        second_demo = api.post("/api/demo").json()
        assert second_demo["id"] == case["id"]
        assert second_demo["token"] == case["token"]

        auth = {"Authorization": f"Bearer {case['token']}"}
        case_path = f"/api/cases/{case['id']}"
        report = api.get(case_path + "/report", headers=auth)
        assert report.status_code == 200
        assert {finding["field"] for finding in report.json()["findings"]} == {"date_of_birth"}

        document_id = case["documents"][0]["id"]
        malformed_json = {**auth, "Content-Type": "application/json"}
        edits = [
            api.patch(case_path + "/profile", headers=malformed_json, content=b"{not json"),
            api.patch(case_path + f"/documents/{document_id}", headers=malformed_json, content=b"{not json"),
            api.post(case_path + "/documents", headers={
                **auth, "Content-Type": "multipart/form-data"
            }, content=b"not a valid multipart body"),
            api.delete(case_path + f"/documents/{document_id}", headers=auth),
            api.put(case_path + "/experience-rating", headers=malformed_json, content=b"{not json"),
            api.delete(case_path, headers=auth),
            api.post(case_path + "/chat", headers=malformed_json, content=b"{not json"),
        ]
        assert [response.status_code for response in edits] == [403] * len(edits)

        readback = api.get(case_path, headers=auth)
        assert readback.status_code == 200
        assert readback.json()["documents"] == case["documents"]
        assert readback.json()["messages"] == []
        with sqlite3.connect(database) as connection:
            assert connection.execute("SELECT COUNT(*) FROM cases").fetchone()[0] == 1

    assert provider_calls == []
