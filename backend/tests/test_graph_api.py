import pytest

from backend.tests.authenticated_client import authenticated_client
from backend.app.main import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(
        f"sqlite:///{tmp_path / 'test.db'}"
    )

    with authenticated_client(app) as test_client:
        yield test_client


def create_workspace(client, name="Demo Business"):
    response = client.post(
        "/api/v1/workspaces",
        json={"name": name},
    )

    assert response.status_code == 201

    return response.json()["id"]


def graph_url(workspace_id):
    return (
        f"/api/v1/workspaces/{workspace_id}"
        "/dependency-graphs"
    )


def graph_payload():
    return {
        "name": "Field Services Operations",
        "nodes": [
            {
                "id": "crm",
                "label": "CRM System",
                "kind": "system",
            },
            {
                "id": "backup",
                "label": "Customer Export",
                "kind": "dataset",
            },
            {
                "id": "scheduler",
                "label": "Scheduling System",
                "kind": "system",
            },
            {
                "id": "dispatch",
                "label": "Job Dispatch",
                "kind": "process",
                "critical": True,
            },
        ],
        "requirements": [
            {
                "dependent_id": "dispatch",
                "group_id": "customer-data",
                "prerequisite_ids": ["crm", "backup"],
            },
            {
                "dependent_id": "dispatch",
                "group_id": "scheduling",
                "prerequisite_ids": ["scheduler"],
            },
        ],
    }


def upload_dataset(client, workspace_id):
    response = client.post(
        f"/api/v1/workspaces/{workspace_id}/datasets",
        data={
            "name": "Customers",
            "source_system": "Demo CRM",
        },
        files={
            "file": (
                "customers.csv",
                b"customer_id,name\nC001,Demo Customer\n",
                "text/csv",
            )
        },
    )

    assert response.status_code == 201

    return response.json()["id"]


def test_create_list_and_get_graph(client):
    workspace_id = create_workspace(client)
    url = graph_url(workspace_id)

    response = client.post(
        url,
        json=graph_payload(),
    )

    assert response.status_code == 201

    graph = response.json()

    assert len(graph["nodes"]) == 4

    listing = client.get(url)
    assert listing.status_code == 200
    assert len(listing.json()) == 1

    detail = client.get(f"{url}/{graph['id']}")
    assert detail.status_code == 200
    assert detail.json() == graph


def test_cycle_rejected(client):
    workspace_id = create_workspace(client)
    payload = graph_payload()

    payload["requirements"].append({
        "dependent_id": "crm",
        "group_id": "cycle",
        "prerequisite_ids": ["dispatch"],
    })

    response = client.post(
        graph_url(workspace_id),
        json=payload,
    )

    assert response.status_code == 422
    assert client.get(graph_url(workspace_id)).json() == []


def test_unknown_dependency_rejected(client):
    workspace_id = create_workspace(client)
    payload = graph_payload()

    payload["requirements"][0]["prerequisite_ids"] = [
        "missing-system"
    ]

    response = client.post(
        graph_url(workspace_id),
        json=payload,
    )

    assert response.status_code == 422


def test_graph_workspace_scoping(client):
    first = create_workspace(client, "Business One")
    second = create_workspace(client, "Business Two")

    graph = client.post(
        graph_url(first),
        json=graph_payload(),
    ).json()

    response = client.get(
        f"{graph_url(second)}/{graph['id']}"
    )

    assert response.status_code == 404

    analysis = client.get(
        f"{graph_url(second)}/{graph['id']}/analysis"
    )

    assert analysis.status_code == 404
    assert client.get(graph_url(second)).json() == []


def test_missing_workspace(client):
    response = client.post(
        graph_url("missing"),
        json=graph_payload(),
    )

    assert response.status_code == 404


def test_dataset_link(client):
    workspace_id = create_workspace(client)

    dataset_id = upload_dataset(
        client,
        workspace_id,
    )

    payload = graph_payload()
    payload["nodes"][1]["dataset_id"] = dataset_id

    response = client.post(
        graph_url(workspace_id),
        json=payload,
    )

    assert response.status_code == 201

    assert (
        response.json()["nodes"][1]["dataset_id"]
        == dataset_id
    )


def test_cross_workspace_dataset_rejected(client):
    first = create_workspace(client, "Business One")
    second = create_workspace(client, "Business Two")

    dataset_id = upload_dataset(client, first)

    payload = graph_payload()
    payload["nodes"][1]["dataset_id"] = dataset_id

    response = client.post(
        graph_url(second),
        json=payload,
    )

    assert response.status_code == 422


def test_structural_single_point_of_failure(client):
    workspace_id = create_workspace(client)
    url = graph_url(workspace_id)

    graph = client.post(
        url,
        json=graph_payload(),
    ).json()

    response = client.get(
        f"{url}/{graph['id']}/analysis"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["node_count"] == 4

    impacts = {
        item["failed_node_id"]: item
        for item in result["single_points_of_failure"]
    }

    assert "scheduler" in impacts

    assert "dispatch" in impacts[
        "scheduler"
    ]["affected_critical_processes"]

    assert "crm" not in impacts
    assert "backup" not in impacts


def test_graph_persistence(tmp_path):
    database_url = (
        f"sqlite:///{tmp_path / 'persistent.db'}"
    )

    with authenticated_client(create_app(database_url)) as client:
        workspace_id = create_workspace(client)
        url = graph_url(workspace_id)

        response = client.post(
            url,
            json=graph_payload(),
        )

        assert response.status_code == 201

        graph_id = response.json()["id"]

    with authenticated_client(create_app(database_url)) as client:
        response = client.get(f"{url}/{graph_id}")

        assert response.status_code == 200
        assert len(response.json()["nodes"]) == 4
