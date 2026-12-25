import pytest

from fastapi.testclient import TestClient
from backend.app.main import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(
        f"sqlite:///{tmp_path / 'simulation.db'}"
    )

    with TestClient(app) as test_client:
        yield test_client


def create_workspace(client, name="Demo Business"):
    response = client.post(
        "/api/v1/workspaces",
        json={"name": name},
    )

    assert response.status_code == 201

    return response.json()["id"]


def create_graph(client, workspace_id):
    payload = {
        "name": "Business Operations",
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

    response = client.post(
        f"/api/v1/workspaces/{workspace_id}/dependency-graphs",
        json=payload,
    )

    assert response.status_code == 201, response.text

    return response.json()["id"]


def simulation_url(workspace_id, graph_id):
    return (
        f"/api/v1/workspaces/{workspace_id}"
        f"/dependency-graphs/{graph_id}/simulations"
    )


def simulation_payload():
    return {
        "name": "Scheduling System Outage",
        "failed_node_ids": ["scheduler"],
        "baseline_states": {
            "crm": "available",
            "backup": "available",
            "scheduler": "available",
        },
    }


def setup_graph(client):
    workspace_id = create_workspace(client)
    graph_id = create_graph(client, workspace_id)

    return workspace_id, graph_id


def test_create_and_get_simulation(client):
    workspace_id, graph_id = setup_graph(client)
    url = simulation_url(workspace_id, graph_id)

    response = client.post(
        url,
        json=simulation_payload(),
    )

    assert response.status_code == 201, response.text

    run = response.json()

    assert run["graph_id"] == graph_id

    assert (
        run["engine_version"]
        == "dependency-simulation-v1"
    )

    critical = run["result"]["critical_processes"]

    assert critical["baseline"]["available"] == 1
    assert critical["scenario"]["unavailable"] == 1

    assert critical["available_to_unavailable"] == [
        "dispatch"
    ]

    detail = client.get(f"{url}/{run['id']}")

    assert detail.status_code == 200
    assert detail.json() == run


def test_alternative_dependency_survives(client):
    workspace_id, graph_id = setup_graph(client)
    url = simulation_url(workspace_id, graph_id)

    payload = simulation_payload()
    payload["failed_node_ids"] = ["crm"]

    response = client.post(url, json=payload)

    assert response.status_code == 201

    critical = response.json()[
        "result"
    ]["critical_processes"]

    assert critical["scenario"]["available"] == 1
    assert critical["scenario"]["unavailable"] == 0


def test_unknown_baseline(client):
    workspace_id, graph_id = setup_graph(client)
    url = simulation_url(workspace_id, graph_id)

    payload = simulation_payload()
    payload.pop("baseline_states")

    response = client.post(url, json=payload)

    assert response.status_code == 201

    critical = response.json()[
        "result"
    ]["critical_processes"]

    assert critical["baseline"]["unknown"] == 1

    assert critical["unknown_to_unavailable"] == [
        "dispatch"
    ]


@pytest.mark.parametrize(
    "changes",
    [
        {"failed_node_ids": []},
        {"failed_node_ids": ["crm", "crm"]},
        {"failed_node_ids": ["missing"]},
        {"baseline_states": {"missing": "available"}},
        {"baseline_states": {"crm": "invalid"}},
    ],
)
def test_invalid_simulation_not_persisted(
    client,
    changes,
):
    workspace_id, graph_id = setup_graph(client)
    url = simulation_url(workspace_id, graph_id)

    payload = simulation_payload()
    payload.update(changes)

    response = client.post(url, json=payload)

    assert response.status_code == 422
    assert client.get(url).json() == []


def test_simulation_scoping(client):
    workspace_id, graph_id = setup_graph(client)

    url = simulation_url(
        workspace_id,
        graph_id,
    )

    response = client.post(
        url,
        json=simulation_payload(),
    )

    assert response.status_code == 201

    run_id = response.json()["id"]

    other_workspace = create_workspace(
        client,
        "Other Workspace",
    )

    wrong_workspace_url = simulation_url(
        other_workspace,
        graph_id,
    )

    assert client.get(
        f"{wrong_workspace_url}/{run_id}"
    ).status_code == 404

    other_graph = create_graph(
        client,
        workspace_id,
    )

    other_graph_url = simulation_url(
        workspace_id,
        other_graph,
    )

    assert client.get(
        f"{other_graph_url}/{run_id}"
    ).status_code == 404

    assert client.get(other_graph_url).json() == []


def test_simulation_list_pagination(client):
    workspace_id, graph_id = setup_graph(client)
    url = simulation_url(workspace_id, graph_id)

    for index in range(3):
        payload = simulation_payload()
        payload["name"] = f"Drill {index}"

        response = client.post(url, json=payload)

        assert response.status_code == 201

    listing = client.get(url)

    assert listing.status_code == 200
    assert len(listing.json()) == 3

    first = client.get(f"{url}?limit=1").json()

    second = client.get(
        f"{url}?limit=1&offset=1"
    ).json()

    assert len(first) == 1
    assert len(second) == 1
    assert first[0]["id"] != second[0]["id"]


def test_missing_graph(client):
    workspace_id = create_workspace(client)

    response = client.post(
        simulation_url(workspace_id, "missing"),
        json=simulation_payload(),
    )

    assert response.status_code == 404


def test_simulation_persistence(tmp_path):
    database_url = (
        f"sqlite:///{tmp_path / 'persistent.db'}"
    )

    with TestClient(create_app(database_url)) as client:
        workspace_id, graph_id = setup_graph(client)
        url = simulation_url(workspace_id, graph_id)

        response = client.post(
            url,
            json=simulation_payload(),
        )

        assert response.status_code == 201

        original = response.json()

    with TestClient(create_app(database_url)) as client:
        response = client.get(
            f"{url}/{original['id']}"
        )

        assert response.status_code == 200
        assert response.json() == original
