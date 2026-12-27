import pytest

from fastapi.testclient import TestClient
from backend.app.main import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(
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

    with TestClient(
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

    with TestClient(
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
