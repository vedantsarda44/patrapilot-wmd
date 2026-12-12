from fastapi.testclient import TestClient

from api.index import DEMO_CASE_ID, DEMO_TOKEN, create_preview_app


def test_vercel_prefixed_routes_reach_stateless_preview_and_spa_fallback():
    with TestClient(create_preview_app()) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["public_preview_read_only"] is True
        assert health.json()["case_storage_mode"] == "stateless"
        assert health.json()["read_only_demo_chat"] is True
        assert health.json()["case_retention_days"] == 0
        assert health.headers["cache-control"] == "no-store"

        general = client.post("/api/general-chat", json={"message": "What does Non-ECR status mean?"})
        assert general.status_code == 200, general.text
        assert general.json()["sources"]
        assert "Non-ECR" in general.json()["answer"]

        prior_question = "I am checking Non-ECR eligibility."
        first_turn = client.post("/api/general-chat", json={"message": prior_question})
        assert first_turn.status_code == 200, first_turn.text
        followup = client.post("/api/general-chat", json={
            "message": "What proof do I need if I am above age 50?",
            "history": [
                {"role": "user", "content": prior_question},
                {"role": "assistant", "content": "I can explain which proof applies."},
            ],
        })
        assert followup.status_code == 200, followup.text
        assert "all persons above the age of 50 years" in followup.json()["answer"]
        assert "authorized birth certificate" in followup.json()["answer"]

        browser_headers = {"Accept": "text/html"}
        home = client.get("/", headers=browser_headers)
        client_route = client.get("/preview-example", headers=browser_headers)
        assert home.status_code == client_route.status_code == 200
        assert "PatraPilot" in home.text
        assert client_route.text == home.text

        unknown_api = client.get("/api/not-a-route")
        assert unknown_api.status_code == 404
        assert "detail" in unknown_api.json()


def test_vercel_prefixed_demo_nested_routes_and_read_only_gate():
    with TestClient(create_preview_app()) as client:
        created = client.post("/api/demo")
        assert created.status_code == 201, created.text
        demo = created.json()
        assert demo["id"] == DEMO_CASE_ID
        assert demo["token"] == DEMO_TOKEN
        assert demo["is_demo"] is True

        headers = {"Authorization": f"Bearer {demo['token']}"}
        base = f"/api/cases/{demo['id']}"
        case = client.get(base, headers=headers)
        report = client.get(f"{base}/report", headers=headers)
        first_chat = client.post(f"{base}/chat", headers=headers,
                                 json={"message": "What about my date of birth?"})
        chat = client.post(f"{base}/chat", headers=headers, json={
            "message": "What should I bring?",
            "history": [
                {"role": "user", "content": "What about my date of birth?"},
                {"role": "assistant", "content": "The records show two different dates."},
            ],
        })
        assert case.status_code == report.status_code == first_chat.status_code == chat.status_code == 200
        assert report.json()["findings"]
        assert "2001-04-19" in first_chat.json()["answer"]
        assert "2001-04-20" in first_chat.json()["answer"]
        assert "Proof of date of birth" in chat.json()["answer"]
        assert "Proof of address" not in chat.json()["answer"]
        assert chat.json()["experiment"] is None
        assert client.get(base).status_code == 404

        malformed = {"Authorization": headers["Authorization"], "Content-Type": "application/json"}
        blocked = client.patch(f"{base}/profile", headers=malformed, content=b"{not json")
        assert blocked.status_code == 403
        assert "read-only" in blocked.json()["detail"].casefold()

        upload = client.post(
            f"{base}/documents",
            headers={"Authorization": headers["Authorization"], "Content-Type": "multipart/form-data"},
            content=b"not a valid multipart body",
        )
        assert upload.status_code == 403
        unchanged = client.get(base, headers=headers)
        assert unchanged.status_code == 200
        assert unchanged.json()["messages"] == []


def test_vercel_preview_rejects_history_over_the_client_bounds():
    invalid_histories = [
        [{"role": "user", "content": "topic"}] * 7,
        [{"role": "system", "content": "not an allowed role"}],
        [{"role": "user", "content": "x" * 1001}],
    ]
    with TestClient(create_preview_app()) as client:
        for history in invalid_histories:
            response = client.post("/api/general-chat", json={
                "message": "What should I bring?", "history": history,
            })
            assert response.status_code == 422
