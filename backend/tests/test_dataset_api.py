import hashlib

import pytest
from backend.tests.authenticated_client import authenticated_client

from backend.app.engine.ingestion import MAX_FILE_BYTES
from backend.app.main import create_app


@pytest.fixture
def client(tmp_path):
    url = f"sqlite:///{tmp_path / 'dataset_test.db'}"

    with authenticated_client(create_app(url)) as test_client:
        yield test_client


def create_workspace(client, name="Demo Business"):
    response = client.post(
        "/api/v1/workspaces",
        json={"name": name},
    )

    assert response.status_code == 201
    return response.json()["id"]


def upload(
    client,
    workspace_id,
    content=b"Customer ID,Email\nC-001,\n",
    filename="customers.csv",
    **extra,
):
    return client.post(
        f"/api/v1/workspaces/{workspace_id}/datasets",
        files={
            "file": (filename, content, "text/csv")
        },
        data={
            "name": "Customers",
            "source_system": "Demo CRM",
            **extra,
        },
    )


def test_dataset_import(client):
    workspace_id = create_workspace(client)
    content = b"id,name\n1,Demo\n"

    response = upload(
        client,
        workspace_id,
        content=content,
        snapshot_at="2025-01-01T12:00:00Z",
    )

    assert response.status_code == 201

    dataset = response.json()

    assert dataset["row_count"] == 1
    assert dataset["columns"] == ["id", "name"]
    assert dataset["source_system"] == "Demo CRM"
    assert dataset["checksum"] == hashlib.sha256(
        content
    ).hexdigest()
    assert dataset["snapshot_at"] is not None


def test_dataset_listing(client):
    workspace_id = create_workspace(client)
    assert upload(client, workspace_id).status_code == 201

    response = client.get(
        f"/api/v1/workspaces/{workspace_id}/datasets"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_record_pagination(client):
    workspace_id = create_workspace(client)

    dataset = upload(
        client,
        workspace_id,
        content=b"id,name\n1,A\n2,B\n3,C\n",
    ).json()

    response = client.get(
        f"/api/v1/workspaces/{workspace_id}/datasets/"
        f"{dataset['id']}/records?offset=1&limit=1"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total"] == 3
    assert len(result["records"]) == 1
    assert result["records"][0]["data"]["name"] == "B"


def test_missing_workspace_upload(client):
    response = upload(client, "missing")

    assert response.status_code == 404


def test_invalid_csv_not_persisted(client):
    workspace_id = create_workspace(client)

    response = upload(
        client,
        workspace_id,
        content=b"id,name\n1\n",
    )

    assert response.status_code == 422

    datasets = client.get(
        f"/api/v1/workspaces/{workspace_id}/datasets"
    )

    assert datasets.json() == []


def test_unsupported_file_type(client):
    workspace_id = create_workspace(client)

    response = upload(
        client,
        workspace_id,
        filename="customers.pdf",
    )

    assert response.status_code == 415


def test_oversized_file(client):
    workspace_id = create_workspace(client)

    response = upload(
        client,
        workspace_id,
        content=b"x" * (MAX_FILE_BYTES + 1),
    )

    assert response.status_code == 413


def test_workspace_scoping(client):
    first = create_workspace(client, "Business A")
    second = create_workspace(client, "Business B")

    dataset = upload(client, first).json()
    dataset_id = dataset["id"]

    response = client.get(
        f"/api/v1/workspaces/{second}/datasets/{dataset_id}"
    )

    assert response.status_code == 404

    response = client.get(
        f"/api/v1/workspaces/{second}/datasets/"
        f"{dataset_id}/records"
    )

    assert response.status_code == 404


def test_empty_snapshot(client):
    workspace_id = create_workspace(client)

    response = upload(
        client,
        workspace_id,
        content=b"id,name\n",
    )

    assert response.status_code == 201
    assert response.json()["row_count"] == 0
    assert response.json()["snapshot_at"] is None


def test_snapshot_requires_timezone(client):
    workspace_id = create_workspace(client)

    response = upload(
        client,
        workspace_id,
        snapshot_at="2025-01-01T12:00:00",
    )

    assert response.status_code == 422
