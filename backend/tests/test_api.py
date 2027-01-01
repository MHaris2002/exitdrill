import pytest
from backend.tests.authenticated_client import authenticated_client

from backend.app.main import create_app


@pytest.fixture
def client(tmp_path):
    database_url = f"sqlite:///{tmp_path / 'test.db'}"
    app = create_app(database_url)

    with authenticated_client(app) as test_client:
        yield test_client


def test_health(client):
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["database"] == "connected"


def test_create_and_list_workspaces(client):
    response = client.post(
        "/api/v1/workspaces",
        json={"name": "Demo Business"},
    )

    assert response.status_code == 201

    workspace = response.json()
    assert workspace["name"] == "Demo Business"

    result = client.get("/api/v1/workspaces")
    assert result.status_code == 200
    assert result.json()[0]["id"] == workspace["id"]

    detail = client.get(
        f"/api/v1/workspaces/{workspace['id']}"
    )
    assert detail.status_code == 200


def test_missing_workspace(client):
    response = client.get("/api/v1/workspaces/missing")

    assert response.status_code == 404


def test_invalid_workspace(client):
    response = client.post(
        "/api/v1/workspaces",
        json={"name": "   "},
    )

    assert response.status_code == 422


def test_workspace_persistence(tmp_path):
    url = f"sqlite:///{tmp_path / 'persistent.db'}"

    with authenticated_client(create_app(url)) as client:
        response = client.post(
            "/api/v1/workspaces",
            json={"name": "Persistent Business"},
        )
        assert response.status_code == 201
        workspace_id = response.json()["id"]

    with authenticated_client(create_app(url)) as client:
        response = client.get(
            f"/api/v1/workspaces/{workspace_id}"
        )
        assert response.status_code == 200
