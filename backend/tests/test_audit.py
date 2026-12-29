import pytest

from backend.tests.test_authorization import (
    ALICE,
    BOB,
    HEADERS,
    access_client,
    create_workspace,
    login,
)

from backend.tests.test_rbac import (
    prepare_workspace,
    grant_role,
)


def events(client, base, **filters):

    response = client.get(
        base + "/audit-events",
        params=filters,
    )

    assert response.status_code == 200, response.text

    return response.json()


def test_workspace_creation_audited(access_client):

    _, client = access_client

    base = prepare_workspace(client)

    result = events(
        client,
        base,
        action="workspace.created",
    )

    assert result["total"] == 1

    event = result["items"][0]

    assert event["outcome"] == "success"
    assert event["actor_role"] == "owner"
    assert event["status_code"] == 201
    assert event["target_id"] == event["workspace_id"]


def test_dataset_import_audited(access_client):

    _, client = access_client
    base = prepare_workspace(client)

    response = client.post(
        base + "/datasets",
        data={
            "name": "Audit demonstration",
            "source_system": "Demo CRM",
        },
        files={
            "file": (
                "customers.csv",
                b"id,name\n1,DO_NOT_LOG_RECORD_CONTENT\n",
                "text/csv",
            )
        },
        headers=HEADERS,
    )

    assert response.status_code == 201, response.text

    result = events(
        client,
        base,
        action="dataset.imported",
    )

    assert result["total"] == 1
    assert result["items"][0]["outcome"] == "success"

    assert "DO_NOT_LOG_RECORD_CONTENT" not in str(result)


def test_member_added_audited(access_client):

    _, client = access_client

    base = prepare_workspace(client)

    member = grant_role(client, base, "viewer")

    result = events(
        client,
        base,
        action="member.added",
    )

    assert result["total"] == 1

    assert result["items"][0]["target_id"] == (
        member["user_id"]
    )


def test_role_change_audited(access_client):

    _, client = access_client

    base = prepare_workspace(client)

    member = grant_role(client, base, "viewer")

    response = client.patch(
        base + "/memberships/" + member["user_id"],
        json={"role": "analyst"},
        headers=HEADERS,
    )

    assert response.status_code == 200

    result = events(
        client,
        base,
        action="member.role_changed",
    )

    assert result["total"] == 1

    assert result["items"][0]["target_id"] == (
        member["user_id"]
    )


def test_member_removal_audited(access_client):

    _, client = access_client

    base = prepare_workspace(client)

    member = grant_role(client, base, "viewer")

    response = client.delete(
        base + "/memberships/" + member["user_id"],
        headers=HEADERS,
    )

    assert response.status_code == 204

    result = events(
        client,
        base,
        action="member.removed",
    )

    assert result["total"] == 1

    assert result["items"][0]["target_id"] == (
        member["user_id"]
    )


def test_denied_operation_audited(access_client):

    _, client = access_client

    base = prepare_workspace(client)

    member = grant_role(client, base, "viewer")

    login(client, BOB)

    response = client.post(
        base + "/datasets",
        headers=HEADERS,
    )

    assert response.status_code == 403

    login(client, ALICE)

    result = events(
        client,
        base,
        action="dataset.imported",
        outcome="denied",
    )

    assert result["total"] == 1

    event = result["items"][0]

    assert event["actor_role"] == "viewer"
    assert event["actor_user_id"] == member["user_id"]
    assert event["status_code"] == 403


@pytest.mark.parametrize(
    "role,expected_status",
    [
        ("administrator", 200),
        ("analyst", 403),
        ("viewer", 403),
    ],
)
def test_audit_permissions(
    access_client,
    role,
    expected_status,
):

    _, client = access_client

    base = prepare_workspace(client)

    grant_role(client, base, role)

    login(client, BOB)

    response = client.get(
        base + "/audit-events"
    )

    assert response.status_code == expected_status


def test_audit_workspace_isolation(access_client):

    _, client = access_client

    company_a = prepare_workspace(client)

    login(client, BOB)

    company_b_id = create_workspace(
        client,
        "Separate Audit Workspace",
    )

    company_b = (
        f"/api/v1/workspaces/{company_b_id}"
    )

    response = client.get(
        company_a + "/audit-events"
    )

    assert response.status_code == 404

    result = events(client, company_b)

    assert result["total"] >= 1

    assert all(
        item["workspace_id"] == company_b_id
        for item in result["items"]
    )


def test_audit_pagination(access_client):

    _, client = access_client

    base = prepare_workspace(client)

    grant_role(client, base, "viewer")

    first = events(client, base, limit=1, offset=0)
    second = events(client, base, limit=1, offset=1)

    assert first["total"] >= 2
    assert len(first["items"]) == 1
    assert len(second["items"]) == 1

    assert first["items"][0]["id"] != (
        second["items"][0]["id"]
    )


def test_invalid_audit_limit(access_client):

    _, client = access_client

    base = prepare_workspace(client)

    response = client.get(
        base + "/audit-events",
        params={"limit": 101},
    )

    assert response.status_code == 422


def test_reading_audit_does_not_create_event(access_client):

    _, client = access_client

    base = prepare_workspace(client)

    first = events(client, base)
    second = events(client, base)

    assert first["total"] == second["total"]


def test_anonymous_audit_rejected(access_client):

    _, client = access_client

    response = client.get(
        "/api/v1/workspaces/example/audit-events"
    )

    assert response.status_code == 401
