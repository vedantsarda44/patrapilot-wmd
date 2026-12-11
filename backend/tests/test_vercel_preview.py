from fastapi.testclient import TestClient

from api.index import DEMO_CASE_ID, DEMO_TOKEN, create_preview_app


def test_vercel_prefixed_routes_reach_stateless_preview_and_spa_fallback():
    with TestClient(create_preview_app()) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["public_preview_read_only"] is True
        assert health.json()["case_retention_days"] == 0
        assert health.headers["cache-control"] == "no-store"

        general = client.post("/api/general-chat", json={"message": "What does Non-ECR status mean?"})
        assert general.status_code == 200, general.text
        assert general.json()["sources"]
        assert "Non-ECR" in general.json()["answer"]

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
        chat = client.post(f"{base}/chat", headers=headers, json={"message": "What should I check first?"})
        assert case.status_code == report.status_code == chat.status_code == 200
        assert report.json()["findings"]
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
