import pytest

from backend.tests.authenticated_client import authenticated_client
from backend.app.main import create_app


@pytest.fixture
def client(tmp_path):
    with authenticated_client(
        create_app(
            f"sqlite:///{tmp_path / 'recovery.db'}"
        )
    ) as test_client:
        yield test_client


def workspace(client, name="Demo Business"):
    response = client.post(
        "/api/v1/workspaces",
        json={"name": name},
    )

    assert response.status_code == 201

    return response.json()["id"]


def upload(
    client,
    workspace_id,
    content=b"id,name\nC001,Demo Customer\n",
    name="Customers",
):
    response = client.post(
        f"/api/v1/workspaces/{workspace_id}/datasets",

        data={
            "name": name,
            "source_system": "Demo CRM",
        },

        files={
            "file": (
                "customers.csv",
                content,
                "text/csv",
            )
        },
    )

    assert response.status_code == 201, response.text

    return response.json()


def policy_url(workspace_id):
    return (
        f"/api/v1/workspaces/{workspace_id}"
        "/recovery-policies"
    )


def create_policy(
    client,
    workspace_id,
    **changes,
):
    config = {
        "key_columns": ["id"],
        "required_values": ["name"],
    }

    config.update(changes)

    return client.post(
        policy_url(workspace_id),
        json={
            "name": "Customer Recovery Policy",
            "config": config,
        },
    )


def run_url(workspace_id, policy_id):
    return (
        f"{policy_url(workspace_id)}"
        f"/{policy_id}/runs"
    )


def setup(client):
    workspace_id = workspace(client)

    dataset = upload(
        client,
        workspace_id,
    )

    policy = create_policy(
        client,
        workspace_id,
    )

    assert policy.status_code == 201

    return (
        workspace_id,
        dataset,
        policy.json()["id"],
    )


def coverage_rule(reference_id):
    return {
        "id": "customer-coverage",
        "mode": "expected_coverage",
        "local_columns": ["id"],
        "reference_dataset_id": reference_id,
        "reference_columns": ["id"],
    }


def test_create_list_get_policy(client):
    workspace_id = workspace(client)

    response = create_policy(
        client,
        workspace_id,
    )

    assert response.status_code == 201

    policy = response.json()

    listing = client.get(
        policy_url(workspace_id)
    ).json()

    assert len(listing) == 1

    detail = client.get(
        f"{policy_url(workspace_id)}/{policy['id']}"
    )

    assert detail.json() == policy


@pytest.mark.parametrize(
    "changes",
    [
        {"key_columns": ["id", "id"]},
        {"minimum_rows": 0},
    ],
)
def test_invalid_policy(client, changes):
    workspace_id = workspace(client)

    response = create_policy(
        client,
        workspace_id,
        **changes,
    )

    assert response.status_code == 422

    assert client.get(
        policy_url(workspace_id)
    ).json() == []


def test_cross_workspace_reference(client):
    first = workspace(client, "First Business")

    second = workspace(client, "Second Business")

    reference = upload(client, first)

    response = create_policy(
        client,
        second,
        relationships=[
            coverage_rule(reference["id"])
        ],
    )

    assert response.status_code == 422


def test_recovery_run_and_history(client):
    workspace_id, dataset, policy_id = setup(client)

    url = run_url(workspace_id, policy_id)

    response = client.post(
        url,
        json={
            "dataset_id": dataset["id"],
        },
    )

    assert response.status_code == 201, response.text

    run = response.json()

    assert run["overall_status"] == "pass"
    assert run["result"]["passed_checks"] == 4

    assert run["evidence"][0]["checksum"] == (
        dataset["checksum"]
    )

    assert run["evidence"][0]["role"] == "candidate"

    assert client.get(url).json()[0]["id"] == run["id"]

    detail = client.get(
        f"{url}/{run['id']}"
    )

    assert detail.json() == run


def test_failed_recovery_verification(client):
    workspace_id = workspace(client)

    dataset = upload(
        client,
        workspace_id,
        b"id,name\nC001,\n",
    )

    policy = create_policy(
        client,
        workspace_id,
    ).json()

    response = client.post(
        run_url(workspace_id, policy["id"]),
        json={"dataset_id": dataset["id"]},
    )

    assert response.status_code == 201

    result = response.json()["result"]

    assert result["overall_status"] == "fail"
    assert result["failed_checks"] == 1


def test_unknown_snapshot_freshness(client):
    workspace_id = workspace(client)

    dataset = upload(client, workspace_id)

    policy = create_policy(
        client,
        workspace_id,
        max_snapshot_age_minutes=60,
    ).json()

    response = client.post(
        run_url(workspace_id, policy["id"]),
        json={"dataset_id": dataset["id"]},
    )

    assert response.status_code == 201

    assert response.json()["overall_status"] == "unknown"


def test_expected_coverage_api(client):
    workspace_id = workspace(client)

    candidate = upload(client, workspace_id)

    reference = upload(
        client,
        workspace_id,
        b"id,name\nC001,Demo\nC002,Other\n",
        name="Expected Customers",
    )

    policy = create_policy(
        client,
        workspace_id,
        relationships=[
            coverage_rule(reference["id"])
        ],
    )

    assert policy.status_code == 201

    response = client.post(
        run_url(
            workspace_id,
            policy.json()["id"],
        ),
        json={
            "dataset_id": candidate["id"],
        },
    )

    assert response.status_code == 201

    run = response.json()

    assert run["overall_status"] == "fail"
    assert len(run["evidence"]) == 2

    finding = next(
        check
        for check in run["result"]["checks"]
        if check["check_id"] == (
            "relationship:customer-coverage"
        )
    )

    assert finding["issue_count"] == 1
    assert finding["sample_row_numbers"] == [2]


def test_self_reference_run_rejected(client):
    workspace_id = workspace(client)

    candidate = upload(client, workspace_id)

    policy = create_policy(
        client,
        workspace_id,
        relationships=[
            coverage_rule(candidate["id"])
        ],
    ).json()

    response = client.post(
        run_url(workspace_id, policy["id"]),
        json={
            "dataset_id": candidate["id"],
        },
    )

    assert response.status_code == 422


def test_workspace_and_policy_scope(client):
    first, dataset, policy_id = setup(client)

    second = workspace(client, "Other Business")

    url = run_url(first, policy_id)

    run = client.post(
        url,
        json={"dataset_id": dataset["id"]},
    ).json()

    assert client.get(
        f"{policy_url(second)}/{policy_id}"
    ).status_code == 404

    other_policy = create_policy(
        client,
        first,
    ).json()

    assert client.get(
        f"{run_url(first, other_policy['id'])}/{run['id']}"
    ).status_code == 404

    other_dataset = upload(client, second)

    assert client.post(
        url,
        json={
            "dataset_id": other_dataset["id"],
        },
    ).status_code == 404


def test_recovery_persistence(tmp_path):
    database_url = (
        f"sqlite:///{tmp_path / 'persistent.db'}"
    )

    with authenticated_client(
        create_app(database_url)
    ) as client:

        workspace_id, dataset, policy_id = setup(client)

        url = run_url(workspace_id, policy_id)

        response = client.post(
            url,
            json={"dataset_id": dataset["id"]},
        )

        assert response.status_code == 201

        original = response.json()

    with authenticated_client(
        create_app(database_url)
    ) as client:

        response = client.get(
            f"{url}/{original['id']}"
        )

        assert response.status_code == 200
        assert response.json() == original


def test_missing_candidate_dataset(client):
    workspace_id, dataset, policy_id = setup(client)

    response = client.post(
        run_url(workspace_id, policy_id),
        json={"dataset_id": "missing"},
    )

    assert response.status_code == 404


def test_evidence_resource_limits(
    client,
    monkeypatch,
):
    import backend.app.recovery_api as recovery_api

    workspace_id, dataset, policy_id = setup(client)

    monkeypatch.setattr(
        recovery_api,
        "MAX_TOTAL_ROWS",
        0,
    )

    response = client.post(
        run_url(workspace_id, policy_id),
        json={
            "dataset_id": dataset["id"],
        },
    )

    assert response.status_code == 413


def evidence_graph(client, workspace_id, dataset_id):

    response = client.post(
        f"/api/v1/workspaces/{workspace_id}/dependency-graphs",
        json={
            "name": "Evidence-Linked Operations",
            "nodes": [
                {
                    "id": "crm",
                    "label": "CRM",
                    "kind": "system",
                },
                {
                    "id": "backup",
                    "label": "Customer Backup",
                    "kind": "dataset",
                    "dataset_id": dataset_id,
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
                    "prerequisite_ids": [
                        "crm",
                        "backup",
                    ],
                },
                {
                    "dependent_id": "dispatch",
                    "group_id": "scheduling",
                    "prerequisite_ids": [
                        "scheduler"
                    ],
                },
            ],
        },
    )

    assert response.status_code == 201, response.text

    return response.json()["id"]


def evidence_url(workspace_id, graph_id):

    return (
        f"/api/v1/workspaces/{workspace_id}"
        f"/dependency-graphs/{graph_id}"
        "/evidence-simulations"
    )


def evidence_setup(
    client,
    content=b"id,name\nC001,Demo Customer\n",
    **policy_changes,
):
    workspace_id = workspace(client)

    candidate = upload(
        client,
        workspace_id,
        content,
    )

    policy = create_policy(
        client,
        workspace_id,
        **policy_changes,
    )

    assert policy.status_code == 201

    policy_id = policy.json()["id"]

    run = client.post(
        run_url(workspace_id, policy_id),
        json={
            "dataset_id": candidate["id"],
        },
    )

    assert run.status_code == 201

    graph_id = evidence_graph(
        client,
        workspace_id,
        candidate["id"],
    )

    payload = {
        "name": "CRM Outage",
        "failed_node_ids": ["crm"],

        "baseline_states": {
            "crm": "available",
            "scheduler": "available",
        },

        "evidence_links": [
            {
                "node_id": "backup",
                "policy_id": policy_id,
                "run_id": run.json()["id"],
            },
        ],
    }

    return (
        workspace_id,
        graph_id,
        candidate,
        payload,
    )


def test_evidence_failed_backup_blocks_continuity(client):

    workspace_id, graph_id, _, payload = evidence_setup(
        client,
        b"id,name\nC001,\n",
    )

    response = client.post(
        evidence_url(workspace_id, graph_id),
        json=payload,
    )

    assert response.status_code == 201, response.text

    result = response.json()

    assert result["decisions"][0]["effective_state"] == (
        "unavailable"
    )

    critical = result["simulation"]["result"][
        "critical_processes"
    ]

    assert critical["available_to_unavailable"] == [
        "dispatch"
    ]


def test_evidence_passing_backup_preserves_continuity(client):

    workspace_id, graph_id, _, payload = evidence_setup(
        client
    )

    url = evidence_url(
        workspace_id,
        graph_id,
    )

    response = client.post(
        url,
        json=payload,
    )

    assert response.status_code == 201, response.text

    result = response.json()

    assert result["decisions"][0]["effective_state"] == (
        "available"
    )

    critical = result["simulation"]["result"][
        "critical_processes"
    ]

    assert critical["scenario"]["available"] == 1

    simulation_id = result["simulation"]["id"]

    detail = client.get(
        f"{url}/{simulation_id}"
    )

    assert detail.status_code == 200
    assert detail.json() == result

    report = client.get(
        f"/api/v1/workspaces/{workspace_id}"
        f"/dependency-graphs/{graph_id}"
        f"/simulations/{simulation_id}/report"
    )

    assert report.status_code == 200

    assert "verification evidence" in (
        report.json()["assumption"]
    )


def test_missing_evidence_remains_unknown(client):

    workspace_id, graph_id, _, payload = evidence_setup(
        client
    )

    payload["evidence_links"] = []

    response = client.post(
        evidence_url(workspace_id, graph_id),
        json=payload,
    )

    assert response.status_code == 201

    result = response.json()

    assert result["decisions"][0]["effective_state"] == (
        "unknown"
    )

    critical = result["simulation"]["result"][
        "critical_processes"
    ]

    assert critical["scenario"]["unknown"] == 1


def test_unknown_verification_propagates(client):

    workspace_id, graph_id, _, payload = evidence_setup(
        client,
        max_snapshot_age_minutes=60,
    )

    response = client.post(
        evidence_url(workspace_id, graph_id),
        json=payload,
    )

    assert response.status_code == 201

    assert response.json()["decisions"][0][
        "effective_state"
    ] == "unknown"


@pytest.mark.parametrize(
    "invalid_case",
    [
        "baseline_override",
        "duplicate_link",
        "non_dataset_link",
        "unknown_link",
    ],
)
def test_invalid_evidence_configuration(
    client,
    invalid_case,
):

    workspace_id, graph_id, _, payload = evidence_setup(
        client
    )

    if invalid_case == "baseline_override":
        payload["baseline_states"]["backup"] = (
            "available"
        )

    elif invalid_case == "duplicate_link":
        payload["evidence_links"].append(
            payload["evidence_links"][0].copy()
        )

    elif invalid_case == "non_dataset_link":
        payload["evidence_links"][0]["node_id"] = (
            "scheduler"
        )

    else:
        payload["evidence_links"][0]["node_id"] = (
            "missing"
        )

    response = client.post(
        evidence_url(workspace_id, graph_id),
        json=payload,
    )

    assert response.status_code == 422


def test_evidence_wrong_dataset_rejected(client):

    workspace_id, _, _, payload = evidence_setup(
        client
    )

    different_dataset = upload(
        client,
        workspace_id,
        b"id,name\nC002,Other Customer\n",
    )

    graph_id = evidence_graph(
        client,
        workspace_id,
        different_dataset["id"],
    )

    response = client.post(
        evidence_url(workspace_id, graph_id),
        json=payload,
    )

    assert response.status_code == 422


def test_cross_workspace_evidence_rejected(client):

    workspace_id, graph_id, _, payload = evidence_setup(
        client
    )

    _, _, _, other_payload = evidence_setup(
        client
    )

    payload["evidence_links"] = (
        other_payload["evidence_links"]
    )

    response = client.post(
        evidence_url(workspace_id, graph_id),
        json=payload,
    )

    assert response.status_code == 404


def test_evidence_simulation_scope(client):

    workspace_id, graph_id, _, payload = evidence_setup(
        client
    )

    response = client.post(
        evidence_url(workspace_id, graph_id),
        json=payload,
    )

    assert response.status_code == 201

    simulation_id = response.json()[
        "simulation"
    ]["id"]

    other_workspace = workspace(
        client,
        "Other Business",
    )

    response = client.get(
        f"{evidence_url(other_workspace, graph_id)}"
        f"/{simulation_id}"
    )

    assert response.status_code == 404


def package_setup(
    client,
    content=b"id,name\nC001,Demo Customer\n",
):

    workspace_id, graph_id, dataset, payload = (
        evidence_setup(client, content)
    )

    response = client.post(
        evidence_url(workspace_id, graph_id),
        json=payload,
    )

    assert response.status_code == 201

    simulation_id = response.json()[
        "simulation"
    ]["id"]

    url = (
        f"{evidence_url(workspace_id, graph_id)}"
        f"/{simulation_id}/package"
    )

    body = {
        "dataset_ids": [dataset["id"]],
        "confirm_sensitive_export": True,
    }

    return (
        workspace_id,
        graph_id,
        simulation_id,
        dataset,
        url,
        body,
    )


def test_portable_package_contents_and_hashes(client):

    from io import BytesIO
    from zipfile import ZipFile
    from hashlib import sha256
    import json

    _, _, _, dataset, url, body = package_setup(
        client
    )

    response = client.post(
        url,
        json=body,
    )

    assert response.status_code == 200

    assert response.headers["content-type"] == (
        "application/zip"
    )

    with ZipFile(BytesIO(response.content)) as archive:

        names = archive.namelist()

        assert "index.html" in names
        assert "manifest.json" in names
        assert "graph.json" in names
        assert "simulation.json" in names
        assert "impact-report.html" in names

        manifest = json.loads(
            archive.read("manifest.json")
        )

        for item in manifest["files"]:

            content = archive.read(item["path"])

            assert sha256(content).hexdigest() == (
                item["sha256"]
            )

            assert len(content) == item["size_bytes"]

        data = json.loads(
            archive.read(
                f"datasets/{dataset['id']}.json"
            )
        )

        assert data["records"][0]["data"]["id"] == (
            "C001"
        )

        assert any(
            name.startswith("verification/")
            for name in names
        )


def test_failed_verification_preserved_in_package(client):

    from io import BytesIO
    from zipfile import ZipFile
    import json

    _, _, _, _, url, body = package_setup(
        client,
        b"id,name\nC001,\n",
    )

    response = client.post(url, json=body)

    assert response.status_code == 200

    with ZipFile(BytesIO(response.content)) as archive:

        manifest = json.loads(
            archive.read("manifest.json")
        )

        decisions = manifest["datasets"][0][
            "decisions"
        ]

        assert decisions[0]["verification_status"] == "fail"

        assert decisions[0]["effective_state"] == (
            "unavailable"
        )


def test_package_requires_export_confirmation(client):

    _, _, _, _, url, body = package_setup(
        client
    )

    body["confirm_sensitive_export"] = False

    response = client.post(url, json=body)

    assert response.status_code == 422


def test_duplicate_package_dataset_ids_rejected(client):

    _, _, _, dataset, url, body = package_setup(
        client
    )

    body["dataset_ids"] = [
        dataset["id"],
        dataset["id"],
    ]

    response = client.post(url, json=body)

    assert response.status_code == 422


def test_unlinked_dataset_export_rejected(client):

    workspace_id, _, _, _, url, body = package_setup(
        client
    )

    unrelated = upload(
        client,
        workspace_id,
    )

    body["dataset_ids"] = [
        unrelated["id"]
    ]

    response = client.post(url, json=body)

    assert response.status_code == 422


def test_package_workspace_scope(client):

    _, graph_id, simulation_id, _, _, body = (
        package_setup(client)
    )

    other_workspace = workspace(
        client,
        "Other Business",
    )

    url = (
        f"{evidence_url(other_workspace, graph_id)}"
        f"/{simulation_id}/package"
    )

    response = client.post(url, json=body)

    assert response.status_code == 404


def test_package_preview_escapes_html(client):

    from io import BytesIO
    from zipfile import ZipFile

    _, _, _, dataset, url, body = package_setup(
        client,
        b"id,name\nC001,<script>alert(1)</script>\n",
    )

    response = client.post(url, json=body)

    assert response.status_code == 200

    with ZipFile(BytesIO(response.content)) as archive:

        preview = archive.read(
            f"datasets/{dataset['id']}.html"
        ).decode("utf-8")

        assert "<script>alert(1)</script>" not in preview

        assert "&lt;script&gt;" in preview


def test_package_source_resource_limit(
    client,
    monkeypatch,
):

    import backend.app.package_api as package_api

    _, _, _, _, url, body = package_setup(
        client
    )

    monkeypatch.setattr(
        package_api,
        "MAX_SOURCE_BYTES",
        0,
    )

    response = client.post(url, json=body)

    assert response.status_code == 413


def test_package_output_resource_limit(
    client,
    monkeypatch,
):

    import backend.app.engine.recovery_package as engine

    _, _, _, _, url, body = package_setup(
        client
    )

    monkeypatch.setattr(
        engine,
        "MAX_PACKAGE_BYTES",
        1,
    )

    response = client.post(url, json=body)

    assert response.status_code == 413


def test_package_only_exports_selected_records(client):

    from io import BytesIO
    from zipfile import ZipFile

    workspace_id, _, _, selected, url, body = (
        package_setup(client)
    )

    unrelated = upload(
        client,
        workspace_id,
        b"id,name\nC999,Unrelated Customer\n",
    )

    response = client.post(url, json=body)

    assert response.status_code == 200

    with ZipFile(BytesIO(response.content)) as archive:

        assert (
            f"datasets/{selected['id']}.json"
            in archive.namelist()
        )

        assert (
            f"datasets/{unrelated['id']}.json"
            not in archive.namelist()
        )
