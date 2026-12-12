import base64
import json
import sqlite3
from datetime import date
from types import SimpleNamespace

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.storage import CaseStore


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
        assert health.json()["case_storage_mode"] == "encrypted_case_store"
        assert health.json()["read_only_demo_chat"] is True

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

        prior_question = "I am checking Non-ECR eligibility."
        first_turn = api.post("/api/general-chat", json={"message": prior_question})
        assert first_turn.status_code == 200, first_turn.text
        followup = api.post("/api/general-chat", json={
            "message": "What proof do I need if I am above age 50?",
            "history": [
                {"role": "user", "content": prior_question},
                {"role": "assistant", "content": "I can explain which proof applies."},
            ],
        })
        assert followup.status_code == 200, followup.text
        assert "all persons above the age of 50 years" in followup.json()["answer"]
        assert "authorized birth certificate" in followup.json()["answer"]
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

        with sqlite3.connect(database) as connection:
            before_chat = connection.execute(
                "SELECT version, payload FROM cases WHERE id = ?", (case["id"],)
            ).fetchone()
        assert before_chat[1].startswith("pp1.")
        prior_demo_question = "What about my date of birth?"
        first_demo_turn = api.post(case_path + "/chat", headers=auth,
                                   json={"message": prior_demo_question})
        assert first_demo_turn.status_code == 200, first_demo_turn.text
        assert "2001-04-19" in first_demo_turn.json()["answer"]
        assert "2001-04-20" in first_demo_turn.json()["answer"]
        demo_chat = api.post(case_path + "/chat", headers=auth, json={
            "message": "What should I bring?",
            "history": [
                {"role": "user", "content": prior_demo_question},
                {"role": "assistant", "content": "The records show two different dates."},
            ],
        })
        assert demo_chat.status_code == 200, demo_chat.text
        assert "Proof of date of birth" in demo_chat.json()["answer"]
        assert "Proof of address" not in demo_chat.json()["answer"]
        assert demo_chat.json()["sources"]
        assert demo_chat.json()["experiment"] is None
        with sqlite3.connect(database) as connection:
            after_chat = connection.execute(
                "SELECT version, payload FROM cases WHERE id = ?", (case["id"],)
            ).fetchone()
        assert after_chat == before_chat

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
        ]
        assert [response.status_code for response in edits] == [403] * len(edits)

        other_store = CaseStore(database, production=True)
        other_store.initialize()
        other_case, other_token = other_store.create({"employment_type": "other"})
        other_chat = api.post(
            f"/api/cases/{other_case['id']}/chat",
            headers={"Authorization": f"Bearer {other_token}", "Content-Type": "application/json"},
            content=b"{not json",
        )
        assert other_chat.status_code == 403

        readback = api.get(case_path, headers=auth)
        assert readback.status_code == 200
        assert readback.json()["documents"] == case["documents"]
        assert readback.json()["messages"] == []
        with sqlite3.connect(database) as connection:
            assert connection.execute("SELECT COUNT(*) FROM cases").fetchone()[0] == 2

    assert provider_calls == []


def test_writable_case_chat_uses_server_history_and_rejects_client_history(tmp_path, monkeypatch):
    monkeypatch.setenv("PATRA_ENV", "development")
    monkeypatch.delenv("PATRA_LOCAL_EXPERT_PREVIEW", raising=False)

    class RecordingProvider:
        mode = "gemini"
        hosted = True

        def __init__(self):
            self.histories = []

        def consult(self, _report, history, _message):
            self.histories.append(history)
            return {"answer": "A recorded reply.", "source_ids": [], "mode": self.mode}

    provider = RecordingProvider()
    app = create_app(tmp_path / "writable-chat.sqlite3", provider=provider,
                     experiment=SimpleNamespace(mode="unconfigured"))
    with TestClient(app) as api:
        created = api.post("/api/cases", json={"synthetic": True})
        assert created.status_code == 201, created.text
        case = created.json()
        path = f"/api/cases/{case['id']}"
        auth = {"Authorization": f"Bearer {case['token']}"}

        first = api.post(path + "/chat", headers=auth,
                         json={"message": "What about my date of birth?"})
        assert first.status_code == 200, first.text
        followup = api.post(path + "/chat", headers=auth, json={"message": "What should I bring?"})
        assert followup.status_code == 200, followup.text
        assert provider.histories[0] == []
        assert [(turn["role"], turn["content"]) for turn in provider.histories[1]] == [
            ("user", "What about my date of birth?"),
            ("assistant", "A recorded reply."),
        ]

        before_rejection = api.get(path, headers=auth).json()["messages"]
        rejected = api.post(path + "/chat", headers=auth, json={
            "message": "What should I bring?",
            "history": [{"role": "user", "content": "What about my address?"}],
        })
        assert rejected.status_code == 422
        assert len(provider.histories) == 2
        assert api.get(path, headers=auth).json()["messages"] == before_rejection


def test_expired_cached_public_demo_is_recreated(tmp_path, monkeypatch):
    configure_public_preview(monkeypatch)
    database = tmp_path / "expired-public-demo.sqlite3"
    app = create_app(database, today=lambda: date(2026, 12, 12),
                     experiment=SimpleNamespace(mode="unconfigured"))
    with TestClient(app) as api:
        first = api.post("/api/demo")
        assert first.status_code == 201, first.text
        first_case = first.json()

        # Simulate retention cleanup while the FastAPI process still has the
        # demo tuple in memory.
        with sqlite3.connect(database) as connection:
            connection.execute("DELETE FROM cases WHERE id = ?", (first_case["id"],))

        reopened = api.post("/api/demo")
        assert reopened.status_code == 201, reopened.text
        second_case = reopened.json()
        assert second_case["id"] != first_case["id"]
        assert api.get(f"/api/cases/{second_case['id']}/report", headers={
            "Authorization": f"Bearer {second_case['token']}"
        }).status_code == 200
