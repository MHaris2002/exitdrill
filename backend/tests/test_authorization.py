import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.auth_models import UserAccount
from backend.app.auth_schemas import AccountCreate
from backend.app.auth_security import create_account
from backend.app.main import create_app
from backend.app.membership_models import (
    WorkspaceMembership,
)
from backend.app.models import Workspace


ORIGIN = "http://127.0.0.1:5173"

HEADERS = {
    "Origin": ORIGIN,
    "X-ExitDrill-Request": "1",
}

ALICE = "alice@example.com"
BOB = "bob@example.com"
PASSWORD = "Test-only-password-2026!"


@pytest.fixture
def access_client(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "EXITDRILL_AUTH_ORIGIN",
        ORIGIN,
    )

    monkeypatch.setenv(
        "EXITDRILL_ALLOW_INSECURE_LOCAL_AUTH",
        "1",
    )

    app = create_app(
        f"sqlite:///{tmp_path / 'access.sqlite3'}"
    )

    with TestClient(app) as client:
        with app.state.session_factory() as db:
            for email, name in [
                (ALICE, "Alice"),
                (BOB, "Bob"),
            ]:
                create_account(
                    db,
                    AccountCreate(
                        email=email,
                        display_name=name,
                        password=PASSWORD,
                    ),
                )

        yield app, client


def login(client, email):
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": PASSWORD,
        },
        headers=HEADERS,
    )

    assert response.status_code == 200

    return response.json()


def create_workspace(client, name):
    response = client.post(
        "/api/v1/workspaces",
        json={"name": name},
        headers=HEADERS,
    )

    assert response.status_code == 201

    return response.json()["id"]


def protected_routes(app, workspace_id):
    routes = []

    schema = app.openapi()

    for template, operations in schema["paths"].items():
        if not template.startswith(
            "/api/v1/workspaces/{workspace_id}"
        ):
            continue

        path = re.sub(
            r"\{([^}]+)\}",
            lambda match: (
                workspace_id
                if match.group(1) == "workspace_id"
                else "missing-resource"
            ),
            template,
        )

        for method in operations:
            if method.lower() in {
                "get", "post", "put", "patch", "delete"
            }:
                routes.append(
                    (method.upper(), path)
                )

    return sorted(routes)


def call_route(client, method, path):
    kwargs = {"headers": HEADERS}

    if method == "POST":
        if path.endswith("/datasets"):
            kwargs["data"] = {
                "name": "Test dataset",
                "source_system": "Test CRM",
            }

            kwargs["files"] = {
                "file": (
                    "test.csv",
                    b"id,name\n1,Demo\n",
                    "text/csv",
                )
            }
        else:
            kwargs["json"] = {}

    return client.request(
        method,
        path,
        **kwargs,
    )


def test_public_health(access_client):
    _, client = access_client

    assert client.get(
        "/api/v1/health"
    ).status_code == 200


def test_anonymous_workspace_listing(access_client):
    _, client = access_client

    assert client.get(
        "/api/v1/workspaces"
    ).status_code == 401


def test_anonymous_workspace_creation(access_client):
    _, client = access_client

    response = client.post(
        "/api/v1/workspaces",
        json={"name": "Unauthorised workspace"},
        headers=HEADERS,
    )

    assert response.status_code == 401


def test_automatic_workspace_ownership(access_client):
    app, client = access_client

    alice = login(client, ALICE)

    workspace_id = create_workspace(
        client,
        "Company A",
    )

    with app.state.session_factory() as db:
        membership = db.get(
            WorkspaceMembership,
            (workspace_id, alice["id"]),
        )

        assert membership is not None
        assert membership.role == "owner"


def test_workspace_listing_isolation(access_client):
    _, client = access_client

    login(client, ALICE)
    company_a = create_workspace(
        client,
        "Company A",
    )

    login(client, BOB)
    company_b = create_workspace(
        client,
        "Company B",
    )

    response = client.get("/api/v1/workspaces")

    assert response.status_code == 200

    assert {
        item["id"] for item in response.json()
    } == {company_b}

    login(client, ALICE)

    response = client.get("/api/v1/workspaces")

    assert {
        item["id"] for item in response.json()
    } == {company_a}


def test_all_workspace_routes_require_authentication(
    access_client,
):
    app, client = access_client

    routes = protected_routes(
        app,
        "missing-workspace",
    )

    assert len(routes) >= 23

    for method, path in routes:
        response = call_route(
            client,
            method,
            path,
        )

        assert response.status_code == 401, (
            method,
            path,
            response.status_code,
            response.text,
        )


def test_all_workspace_routes_reject_other_business(
    access_client,
):
    app, client = access_client

    login(client, ALICE)

    company_a = create_workspace(
        client,
        "Company A",
    )

    login(client, BOB)

    routes = protected_routes(
        app,
        company_a,
    )

    assert len(routes) >= 23

    for method, path in routes:
        response = call_route(
            client,
            method,
            path,
        )

        assert response.status_code == 404, (
            method,
            path,
            response.status_code,
            response.text,
        )


def test_owner_can_access_workspace(access_client):
    _, client = access_client

    login(client, ALICE)

    workspace_id = create_workspace(
        client,
        "Company A",
    )

    response = client.get(
        f"/api/v1/workspaces/{workspace_id}"
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Company A"


def test_explicit_membership_grants_access(access_client):
    app, client = access_client

    login(client, ALICE)

    workspace_id = create_workspace(
        client,
        "Company A",
    )

    with app.state.session_factory() as db:
        bob = db.scalar(
            select(UserAccount).where(
                UserAccount.email == BOB
            )
        )

        db.add(
            WorkspaceMembership(
                workspace_id=workspace_id,
                user_id=bob.id,
                role="member",
            )
        )

        db.commit()

    login(client, BOB)

    response = client.get(
        f"/api/v1/workspaces/{workspace_id}"
    )

    assert response.status_code == 200


def test_membership_revocation(access_client):
    app, client = access_client

    alice = login(client, ALICE)

    workspace_id = create_workspace(
        client,
        "Company A",
    )

    with app.state.session_factory() as db:
        membership = db.get(
            WorkspaceMembership,
            (workspace_id, alice["id"]),
        )

        db.delete(membership)
        db.commit()

    response = client.get(
        f"/api/v1/workspaces/{workspace_id}"
    )

    assert response.status_code == 404


def test_unassigned_legacy_workspace_hidden(
    access_client,
):
    app, client = access_client

    with app.state.session_factory() as db:
        workspace = Workspace(
            name="Legacy workspace",
        )

        db.add(workspace)
        db.commit()
        db.refresh(workspace)

        workspace_id = workspace.id

    login(client, ALICE)

    assert client.get(
        "/api/v1/workspaces"
    ).json() == []

    response = client.get(
        f"/api/v1/workspaces/{workspace_id}"
    )

    assert response.status_code == 404


def test_mutation_requires_trusted_origin(access_client):
    _, client = access_client

    login(client, ALICE)

    response = client.post(
        "/api/v1/workspaces",
        json={"name": "Invalid request"},
        headers={
            "Origin": "https://untrusted.example.com",
            "X-ExitDrill-Request": "1",
        },
    )

    assert response.status_code == 403


def test_mutation_requires_custom_header(access_client):
    _, client = access_client

    login(client, ALICE)

    response = client.post(
        "/api/v1/workspaces",
        json={"name": "Invalid request"},
        headers={"Origin": ORIGIN},
    )

    assert response.status_code == 403


def test_dataset_scoping_across_owned_workspaces(
    access_client,
):
    _, client = access_client

    login(client, ALICE)

    first = create_workspace(
        client,
        "First workspace",
    )

    second = create_workspace(
        client,
        "Second workspace",
    )

    response = client.post(
        f"/api/v1/workspaces/{first}/datasets",
        data={
            "name": "Customers",
            "source_system": "Demo CRM",
        },
        files={
            "file": (
                "customers.csv",
                b"id,name\n1,Demo\n",
                "text/csv",
            )
        },
        headers=HEADERS,
    )

    assert response.status_code == 201

    dataset_id = response.json()["id"]

    assert client.get(
        f"/api/v1/workspaces/{first}/datasets/{dataset_id}"
    ).status_code == 200

    assert client.get(
        f"/api/v1/workspaces/{second}/datasets/{dataset_id}"
    ).status_code == 404


def test_unclassified_route_denied_by_default(
    access_client,
):
    app, client = access_client

    @app.get("/api/v1/test-unclassified")
    def unclassified():
        return {"private": "test content"}

    login(client, ALICE)

    response = client.get(
        "/api/v1/test-unclassified"
    )

    assert response.status_code == 403
