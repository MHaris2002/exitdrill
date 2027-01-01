from types import SimpleNamespace

import pytest

from fastapi.testclient import TestClient

from backend.app import ai_api

from backend.app.ai_analysis import (
    AIAnalysis,
    AIAnalysisError,
)

from backend.app.auth_schemas import AccountCreate

from backend.app.auth_security import create_account

from backend.app.main import create_app

from backend.app.membership_models import (
    WorkspaceMembership,
)

from backend.app.permissions import (
    AI_ANALYZE,
    ROLE_PERMISSIONS,
)


ORIGIN = "http://127.0.0.1:5173"

HEADERS = {
    "Origin": ORIGIN,
    "X-ExitDrill-Request": "1",
}

PASSWORD = "Example-test-password-2026!"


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


@pytest.fixture
def ai_client(tmp_path, monkeypatch):

    monkeypatch.setenv(
        "EXITDRILL_AUTH_ORIGIN",
        ORIGIN,
    )

    monkeypatch.setenv(
        "EXITDRILL_ALLOW_INSECURE_LOCAL_AUTH",
        "1",
    )

    monkeypatch.setenv(
        "EXITDRILL_AI_ENABLED",
        "1",
    )

    app = create_app(
        f"sqlite:///{tmp_path / 'ai_api.sqlite3'}"
    )

    with TestClient(app) as client:

        with app.state.session_factory() as db:

            for email, name in [
                ("owner@example.com", "Owner"),
                ("viewer@example.com", "Viewer"),
                ("outsider@example.com", "Outsider"),
            ]:

                user = create_account(
                    db,
                    AccountCreate(
                        email=email,
                        display_name=name,
                        password=PASSWORD,
                    ),
                )

                if email == "viewer@example.com":
                    viewer_id = user.id

        login(client, "owner@example.com")

        response = client.post(
            "/api/v1/workspaces",
            json={"name": "AI Test Workspace"},
            headers=HEADERS,
        )

        assert response.status_code == 201

        workspace_id = response.json()["id"]

        with app.state.session_factory() as db:

            db.add(
                WorkspaceMembership(
                    workspace_id=workspace_id,
                    user_id=viewer_id,
                    role="member",
                )
            )

            db.commit()

        path = (
            f"/api/v1/workspaces/{workspace_id}"
            "/dependency-graphs/test-graph"
            "/simulations/test-simulation"
            "/ai-analysis"
        )

        yield client, workspace_id, path


@pytest.fixture
def mock_generation(monkeypatch):

    saved_result = {
        "nodes": [
            {
                "node_id": "dispatch",
                "label": "PRIVATE_BUSINESS_LABEL",
                "kind": "process",
                "critical": True,
                "forced_failure": True,
                "baseline": {
                    "status": "available",
                },
                "scenario": {
                    "status": "unavailable",
                },
            }
        ]
    }

    monkeypatch.setattr(
        ai_api,
        "get_simulation",
        lambda *args: SimpleNamespace(
            engine_version="dependency-simulation-v1",
            result=saved_result,
        ),
    )

    def generate(facts):

        assert all(
            "PRIVATE_BUSINESS_LABEL" not in fact.statement
            for fact in facts
        )

        return AIAnalysis.model_validate({
            "summary": {
                "text": "A critical process became unavailable.",
                "evidence_ids": ["F2"],
            },
            "findings": [
                {
                    "text": "Component C1 was explicitly failed.",
                    "evidence_ids": ["F3"],
                },
            ],
            "recommendations": [
                {
                    "priority": "high",
                    "action": "Evaluate recovery options for C1.",
                    "evidence_ids": ["F3"],
                },
            ],
        })

    monkeypatch.setattr(
        ai_api,
        "generate_analysis",
        generate,
    )


def test_ai_permissions():

    assert AI_ANALYZE in ROLE_PERMISSIONS["owner"]

    assert AI_ANALYZE in ROLE_PERMISSIONS["administrator"]

    assert AI_ANALYZE not in ROLE_PERMISSIONS["analyst"]

    assert AI_ANALYZE not in ROLE_PERMISSIONS["viewer"]


def test_anonymous_ai_denied(ai_client):

    client, _, path = ai_client

    client.cookies.clear()

    response = client.post(
        path,
        json={"confirm": True},
        headers=HEADERS,
    )

    assert response.status_code == 401


def test_owner_can_generate_analysis(
    ai_client,
    mock_generation,
):

    client, _, path = ai_client

    response = client.post(
        path,
        json={"confirm": True},
        headers=HEADERS,
    )

    assert response.status_code == 200

    result = response.json()

    assert result["model"] == "qwen3:8b"

    assert result["evidence_mode"] == "model-only"

    assert result["component_aliases"]["C1"] == (
        "dispatch"
    )

    assert result["analysis"]["recommendations"][0][
        "priority"
    ] == "high"

    assert "PRIVATE_BUSINESS_LABEL" not in response.text


def test_viewer_cannot_generate_analysis(
    ai_client,
    mock_generation,
):

    client, _, path = ai_client

    login(client, "viewer@example.com")

    response = client.post(
        path,
        json={"confirm": True},
        headers=HEADERS,
    )

    assert response.status_code == 403


def test_cross_workspace_analysis_denied(
    ai_client,
    mock_generation,
):

    client, _, path = ai_client

    login(client, "outsider@example.com")

    response = client.post(
        path,
        json={"confirm": True},
        headers=HEADERS,
    )

    assert response.status_code == 404


def test_confirmation_required(
    ai_client,
    mock_generation,
):

    client, _, path = ai_client

    response = client.post(
        path,
        json={"confirm": False},
        headers=HEADERS,
    )

    assert response.status_code == 422


def test_missing_simulation(ai_client):

    client, _, path = ai_client

    response = client.post(
        path,
        json={"confirm": True},
        headers=HEADERS,
    )

    assert response.status_code == 404


def test_ai_service_unavailable(
    ai_client,
    mock_generation,
    monkeypatch,
):

    client, _, path = ai_client

    def unavailable(facts):
        raise AIAnalysisError(
            "Local AI service is unavailable.",
            503,
        )

    monkeypatch.setattr(
        ai_api,
        "generate_analysis",
        unavailable,
    )

    response = client.post(
        path,
        json={"confirm": True},
        headers=HEADERS,
    )

    assert response.status_code == 503


def test_ai_audit_event(
    ai_client,
    mock_generation,
):

    client, workspace_id, path = ai_client

    response = client.post(
        path,
        json={"confirm": True},
        headers=HEADERS,
    )

    assert response.status_code == 200

    audit = client.get(
        f"/api/v1/workspaces/{workspace_id}/audit-events"
    )

    assert audit.status_code == 200

    assert any(
        event["action"] == "ai_analysis.generated"
        and event["outcome"] == "success"
        and event["status_code"] == 200
        for event in audit.json()["items"]
    )


def test_mutation_requires_trusted_origin(
    ai_client,
    mock_generation,
):

    client, _, path = ai_client

    response = client.post(
        path,
        json={"confirm": True},
        headers={
            "Origin": "https://untrusted.example.com",
            "X-ExitDrill-Request": "1",
        },
    )

    assert response.status_code == 403
    