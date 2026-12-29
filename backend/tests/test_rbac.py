import pytest

from backend.app.permissions import (
    ROLE_PERMISSIONS,
    ROUTE_PERMISSIONS,
    W,
)

from backend.tests.test_authorization import (
    ALICE,
    BOB,
    HEADERS,
    access_client,
    create_workspace,
    login,
)


def prepare_workspace(client):
    login(client, ALICE)

    workspace_id = create_workspace(
        client,
        "RBAC Demonstration Workspace",
    )

    return f"/api/v1/workspaces/{workspace_id}"


def grant_role(client, base, role):
    response = client.post(
        base + "/memberships",
        json={
            "email": BOB,
            "role": role,
        },
        headers=HEADERS,
    )

    assert response.status_code == 201, response.text

    return response.json()


def test_all_routes_have_permissions(access_client):
    app, _ = access_client

    inventory = {
        (method.upper(), path)
        for path, operations in
        app.openapi()["paths"].items()
        if path == W or path.startswith(W + "/")
        for method in operations
        if method.upper() in {
            "GET", "POST", "PUT",
            "PATCH", "DELETE", "HEAD", "OPTIONS",
        }
    }

    configured = set(ROUTE_PERMISSIONS)

    assert inventory == configured, {
        "unclassified": sorted(inventory - configured),
        "not_registered": sorted(configured - inventory),
    }


def test_owner_access(access_client):
    _, client = access_client

    base = prepare_workspace(client)

    response = client.get(base + "/access")

    assert response.status_code == 200
    assert response.json()["role"] == "owner"

    assert set(response.json()["permissions"]) == (
        ROLE_PERMISSIONS["owner"]
    )


@pytest.mark.parametrize(
    "role",
    ["administrator", "analyst", "viewer"],
)
def test_member_access_profile(access_client, role):
    _, client = access_client

    base = prepare_workspace(client)

    grant_role(client, base, role)

    login(client, BOB)

    response = client.get(base + "/access")

    assert response.status_code == 200
    assert response.json()["role"] == role

    assert set(response.json()["permissions"]) == (
        ROLE_PERMISSIONS[role]
    )


def test_viewer_can_list_datasets(access_client):
    _, client = access_client

    base = prepare_workspace(client)
    grant_role(client, base, "viewer")

    login(client, BOB)

    response = client.get(base + "/datasets")

    assert response.status_code == 200


@pytest.mark.parametrize(
    "method,path",
    [
        ("POST", "/datasets"),
        ("GET", "/datasets/example/records"),
        ("POST", "/dependency-graphs"),
        ("POST", "/recovery-policies"),
        (
            "POST",
            "/dependency-graphs/example/simulations",
        ),
        (
            "POST",
            "/recovery-policies/example/runs",
        ),
        (
            "POST",
            "/dependency-graphs/example/evidence-simulations",
        ),
        (
            "GET",
            "/dependency-graphs/example/simulations/"
            "example/report/download",
        ),
        ("GET", "/memberships"),
    ],
)
def test_viewer_restricted_actions(
    access_client,
    method,
    path,
):
    _, client = access_client

    base = prepare_workspace(client)

    grant_role(client, base, "viewer")
    login(client, BOB)

    response = client.request(
        method,
        base + path,
        headers=HEADERS,
    )

    assert response.status_code == 403, response.text


@pytest.mark.parametrize(
    "role",
    ["administrator", "analyst", "viewer"],
)
def test_only_owner_can_manage_members(
    access_client,
    role,
):
    _, client = access_client

    base = prepare_workspace(client)
    grant_role(client, base, role)

    login(client, BOB)

    response = client.get(base + "/memberships")

    assert response.status_code == 403


def test_administrator_can_import_dataset(access_client):
    _, client = access_client

    base = prepare_workspace(client)
    grant_role(client, base, "administrator")

    login(client, BOB)

    response = client.post(
        base + "/datasets",
        data={
            "name": "Customers",
            "source_system": "Demo CRM",
        },
        files={
            "file": (
                "customers.csv",
                b"id,name\n1,Demo Customer\n",
                "text/csv",
            ),
        },
        headers=HEADERS,
    )

    assert response.status_code == 201, response.text


def test_analyst_cannot_import_dataset(access_client):
    _, client = access_client

    base = prepare_workspace(client)
    grant_role(client, base, "analyst")

    login(client, BOB)

    response = client.post(
        base + "/datasets",
        headers=HEADERS,
    )

    assert response.status_code == 403


@pytest.mark.parametrize("role", ["analyst", "viewer"])
def test_recovery_package_restricted(access_client, role):
    _, client = access_client

    base = prepare_workspace(client)
    grant_role(client, base, role)

    login(client, BOB)

    response = client.post(
        base + "/dependency-graphs/example/"
        "evidence-simulations/example/package",
        headers=HEADERS,
        json={},
    )

    assert response.status_code == 403


def test_owner_can_change_member_role(access_client):
    _, client = access_client

    base = prepare_workspace(client)

    member = grant_role(
        client,
        base,
        "viewer",
    )

    response = client.patch(
        base + "/memberships/" + member["user_id"],
        json={"role": "analyst"},
        headers=HEADERS,
    )

    assert response.status_code == 200
    assert response.json()["role"] == "analyst"

    login(client, BOB)

    response = client.get(base + "/access")

    assert response.json()["role"] == "analyst"


def test_owner_can_revoke_member(access_client):
    _, client = access_client

    base = prepare_workspace(client)
    member = grant_role(client, base, "viewer")

    response = client.delete(
        base + "/memberships/" + member["user_id"],
        headers=HEADERS,
    )

    assert response.status_code == 204

    login(client, BOB)

    response = client.get(base + "/access")

    assert response.status_code == 404


def test_owner_cannot_be_removed(access_client):
    _, client = access_client

    base = prepare_workspace(client)

    owner_id = client.get(
        base + "/access",
    ).json()["user_id"]

    response = client.delete(
        base + "/memberships/" + owner_id,
        headers=HEADERS,
    )

    assert response.status_code == 403


def test_owner_cannot_be_downgraded(access_client):
    _, client = access_client

    base = prepare_workspace(client)

    owner_id = client.get(
        base + "/access",
    ).json()["user_id"]

    response = client.patch(
        base + "/memberships/" + owner_id,
        json={"role": "viewer"},
        headers=HEADERS,
    )

    assert response.status_code == 403


def test_owner_role_cannot_be_granted(access_client):
    _, client = access_client

    base = prepare_workspace(client)

    response = client.post(
        base + "/memberships",
        json={
            "email": BOB,
            "role": "owner",
        },
        headers=HEADERS,
    )

    assert response.status_code == 422


def test_duplicate_membership_rejected(access_client):
    _, client = access_client

    base = prepare_workspace(client)

    grant_role(client, base, "viewer")

    response = client.post(
        base + "/memberships",
        json={
            "email": BOB,
            "role": "analyst",
        },
        headers=HEADERS,
    )

    assert response.status_code == 409
