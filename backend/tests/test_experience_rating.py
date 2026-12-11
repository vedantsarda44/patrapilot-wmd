from datetime import date
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "cases.sqlite3", today=lambda: date(2026, 11, 29),
                               experiment=SimpleNamespace(mode="unconfigured"))) as api:
        yield api


def create_case(client):
    response = client.post("/api/cases", json={})
    assert response.status_code == 201, response.text
    case = response.json()
    return f"/api/cases/{case['id']}", {"Authorization": f"Bearer {case['token']}"}


def test_experience_rating_is_optional_editable_and_returned_on_reload(client):
    path, auth = create_case(client)
    assert client.get(path, headers=auth).json()["experience_rating"] is None

    reply = client.post(path + "/chat", headers=auth, json={"message": "What should I check first?"})
    assert reply.status_code == 200, reply.text

    first = client.put(path + "/experience-rating", headers=auth, json={"rating": 4})
    assert first.status_code == 200, first.text
    assert first.json() == {"experience_rating": 4}
    assert client.get(path, headers=auth).json()["experience_rating"] == 4

    same = client.put(path + "/experience-rating", headers=auth, json={"rating": 4})
    assert same.status_code == 200 and same.json() == {"experience_rating": 4}
    updated = client.put(path + "/experience-rating", headers=auth, json={"rating": 2})
    assert updated.status_code == 200 and updated.json() == {"experience_rating": 2}

    reloaded = client.get(path, headers=auth).json()
    assert reloaded["experience_rating"] == 2
    assert "experience_ratings" not in reloaded


@pytest.mark.parametrize("rating", [1, 2, 3, 4, 5])
def test_experience_rating_accepts_each_integer_value(client, rating):
    path, auth = create_case(client)
    response = client.put(path + "/experience-rating", headers=auth, json={"rating": rating})
    assert response.status_code == 200, response.text
    assert response.json() == {"experience_rating": rating}


@pytest.mark.parametrize("payload", [
    {"rating": 0}, {"rating": 6}, {"rating": -1}, {"rating": 1.0},
    {"rating": "5"}, {"rating": True}, {"rating": None}, {},
    {"rating": 3, "comment": "extra feedback is not accepted"},
])
def test_experience_rating_strictly_rejects_values_outside_one_to_five(client, payload):
    path, auth = create_case(client)
    response = client.put(path + "/experience-rating", headers=auth, json=payload)
    assert response.status_code == 422, response.text
    assert client.get(path, headers=auth).json()["experience_rating"] is None


def test_experience_rating_requires_the_case_token(client):
    path, auth = create_case(client)
    assert client.put(path + "/experience-rating", json={"rating": 5}).status_code == 404
    assert client.put(path + "/experience-rating", headers={"Authorization": "Bearer wrong-token"},
                      json={"rating": 5}).status_code == 404
    assert client.get(path, headers=auth).json()["experience_rating"] is None
