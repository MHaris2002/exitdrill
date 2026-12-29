import pytest

from backend.tests.authenticated_client import authenticated_client
from backend.app.main import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(
        f"sqlite:///{tmp_path / 'simulation.db'}"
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

    with authenticated_client(create_app(database_url)) as client:
        workspace_id, graph_id = setup_graph(client)
        url = simulation_url(workspace_id, graph_id)

        response = client.post(
            url,
            json=simulation_payload(),
        )

        assert response.status_code == 201

        original = response.json()

    with authenticated_client(create_app(database_url)) as client:
        response = client.get(
            f"{url}/{original['id']}"
        )

        assert response.status_code == 200
        assert response.json() == original


def test_business_report_metrics_and_explanation(client):
    workspace_id, graph_id = setup_graph(client)
    url = simulation_url(workspace_id, graph_id)

    run = client.post(
        url,
        json=simulation_payload(),
    ).json()

    response = client.get(
        f"{url}/{run['id']}/report"
    )

    assert response.status_code == 200

    report = response.json()

    assert report["critical_availability_before_pct"] == 100
    assert report["critical_availability_after_pct"] == 0
    assert report["direct_failure_ids"] == ["scheduler"]
    assert report["cascading_impact_ids"] == ["dispatch"]

    findings = {
        item["node_id"]: item
        for item in report["nodes"]
    }

    dispatch = findings["dispatch"]

    assert dispatch["impact_type"] == "cascading_impact"

    groups = dispatch["non_available_requirements"]

    assert groups[0]["group_id"] == "scheduling"

    assert groups[0]["status"] == "unavailable"

    assert any(
        "scheduling" in item
        for item in report["recommendations"]
    )


def test_report_alternative_continuity(client):
    workspace_id, graph_id = setup_graph(client)
    url = simulation_url(workspace_id, graph_id)

    payload = simulation_payload()
    payload["failed_node_ids"] = ["crm"]

    run = client.post(url, json=payload).json()

    report = client.get(
        f"{url}/{run['id']}/report"
    ).json()

    assert report["critical_availability_after_pct"] == 100
    assert report["cascading_impact_ids"] == []


def test_report_unknown_baseline(client):
    workspace_id, graph_id = setup_graph(client)
    url = simulation_url(workspace_id, graph_id)

    payload = simulation_payload()
    payload["baseline_states"] = {}

    run = client.post(url, json=payload).json()

    report = client.get(
        f"{url}/{run['id']}/report"
    ).json()

    assert (
        report["critical_processes"]["baseline"]["unknown"]
        == 1
    )

    assert (
        report["critical_processes"]["available_to_unavailable"]
        == []
    )

    assert (
        report["critical_processes"]["unknown_to_unavailable"]
        == ["dispatch"]
    )


def test_report_without_critical_processes(client):
    workspace_id = create_workspace(client)

    graph = client.post(
        f"/api/v1/workspaces/{workspace_id}/dependency-graphs",
        json={
            "name": "Noncritical Systems",
            "nodes": [
                {
                    "id": "system",
                    "label": "Optional System",
                    "kind": "system",
                }
            ],
            "requirements": [],
        },
    )

    assert graph.status_code == 201

    url = simulation_url(
        workspace_id,
        graph.json()["id"],
    )

    run = client.post(
        url,
        json={
            "name": "Optional System Outage",
            "failed_node_ids": ["system"],
            "baseline_states": {
                "system": "available",
            },
        },
    )

    assert run.status_code == 201

    report = client.get(
        f"{url}/{run.json()['id']}/report"
    ).json()

    assert report["critical_availability_before_pct"] is None
    assert report["critical_availability_after_pct"] is None


def test_report_download_and_html_escaping(client):
    workspace_id, graph_id = setup_graph(client)
    url = simulation_url(workspace_id, graph_id)

    payload = simulation_payload()
    payload["name"] = "<script>alert(1)</script>"

    run = client.post(url, json=payload).json()

    response = client.get(
        f"{url}/{run['id']}/report/download"
    )

    assert response.status_code == 200

    assert "text/html" in response.headers["content-type"]

    assert "attachment" in response.headers[
        "content-disposition"
    ]

    assert "Business Impact Report" in response.text

    assert "<script>alert(1)</script>" not in response.text

    assert (
        "&lt;script&gt;alert(1)&lt;/script&gt;"
        in response.text
    )


def test_report_workspace_scope(client):
    workspace_id, graph_id = setup_graph(client)
    url = simulation_url(workspace_id, graph_id)

    run = client.post(
        url,
        json=simulation_payload(),
    ).json()

    other_workspace = create_workspace(
        client,
        "Other Business",
    )

    other_url = simulation_url(
        other_workspace,
        graph_id,
    )

    assert client.get(
        f"{other_url}/{run['id']}/report"
    ).status_code == 404

    assert client.get(
        f"{other_url}/{run['id']}/report/download"
    ).status_code == 404


def test_missing_simulation_report(client):
    workspace_id, graph_id = setup_graph(client)
    url = simulation_url(workspace_id, graph_id)

    response = client.get(
        f"{url}/missing/report"
    )

    assert response.status_code == 404


def test_report_uses_saved_result(
    client,
    monkeypatch,
):
    import backend.app.simulation_api as simulation_api

    workspace_id, graph_id = setup_graph(client)
    url = simulation_url(workspace_id, graph_id)

    run = client.post(
        url,
        json=simulation_payload(),
    ).json()

    def prohibited_recalculation(*args, **kwargs):
        raise AssertionError(
            "Report must not rerun the simulation"
        )

    monkeypatch.setattr(
        simulation_api,
        "simulate_disruption",
        prohibited_recalculation,
    )

    report_url = f"{url}/{run['id']}/report"

    first = client.get(report_url)
    second = client.get(report_url)

    assert first.status_code == 200
    assert first.json() == second.json()
