import time

import pytest
from sqlalchemy import select

from backend.app.auth_models import LoginSession
from backend.app.auth_schemas import AccountCreate
from backend.app.auth_security import create_account
from backend.app.security_event_models import (
    AccountSecurityEvent,
)
from backend.tests.test_auth import (
    auth_client,
    perform_login,
    EMAIL,
    PASSWORD,
    HEADERS,
)


SECURITY_URL = "/api/v1/auth/security-events"


def stored_events(app):
    with app.state.session_factory() as db:
        return db.scalars(
            select(AccountSecurityEvent)
        ).all()


def test_successful_login_event(auth_client):
    app, client, user_id = auth_client

    assert perform_login(client).status_code == 200

    events = stored_events(app)

    assert len(events) == 1
    assert events[0].actor_user_id == user_id
    assert events[0].action == "auth.login"
    assert events[0].outcome == "success"
    assert events[0].status_code == 200


def test_failed_login_event(auth_client):
    app, client, _ = auth_client

    response = perform_login(
        client,
        password="Incorrect-password",
    )

    assert response.status_code == 401

    events = stored_events(app)

    assert len(events) == 1
    assert events[0].actor_user_id is None
    assert events[0].action == "auth.login"
    assert events[0].outcome == "denied"
    assert events[0].status_code == 401


def test_unknown_account_event(auth_client):
    app, client, _ = auth_client

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "unknown@example.com",
            "password": PASSWORD,
        },
        headers=HEADERS,
    )

    assert response.status_code == 401

    events = stored_events(app)

    assert len(events) == 1
    assert events[0].actor_user_id is None
    assert events[0].outcome == "denied"


def test_denied_origin_event(auth_client):
    app, client, _ = auth_client

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": EMAIL,
            "password": PASSWORD,
        },
        headers={
            "Origin": "https://untrusted.example.com",
            "X-ExitDrill-Request": "1",
        },
    )

    assert response.status_code == 403

    events = stored_events(app)

    assert len(events) == 1
    assert events[0].actor_user_id is None
    assert events[0].status_code == 403
    assert events[0].outcome == "denied"


def test_invalid_payload_event(auth_client):
    app, client, _ = auth_client

    response = perform_login(
        client,
        password="secret-value-" * 100,
    )

    assert response.status_code == 422

    events = stored_events(app)

    assert len(events) == 1
    assert events[0].actor_user_id is None
    assert events[0].outcome == "failed"


def test_authenticated_logout_event(auth_client):
    app, client, user_id = auth_client

    assert perform_login(client).status_code == 200

    response = client.post(
        "/api/v1/auth/logout",
        headers=HEADERS,
    )

    assert response.status_code == 204

    events = stored_events(app)

    logout_events = [
        event for event in events
        if event.action == "auth.logout"
    ]

    assert len(logout_events) == 1
    assert logout_events[0].actor_user_id == user_id
    assert logout_events[0].outcome == "success"
    assert logout_events[0].status_code == 204


def test_anonymous_logout_not_attributed(auth_client):
    app, client, _ = auth_client

    response = client.post(
        "/api/v1/auth/logout",
        headers=HEADERS,
    )

    assert response.status_code == 204
    assert stored_events(app) == []


def test_expired_logout_not_attributed(auth_client):
    app, client, _ = auth_client

    assert perform_login(client).status_code == 200

    with app.state.session_factory() as db:
        session = db.scalar(select(LoginSession))
        session.expires_at = int(time.time()) - 1
        db.commit()

    assert client.post(
        "/api/v1/auth/logout",
        headers=HEADERS,
    ).status_code == 204

    assert len(stored_events(app)) == 1


def test_history_requires_authentication(auth_client):
    _, client, _ = auth_client

    assert client.get(
        SECURITY_URL
    ).status_code == 401


def test_history_excludes_anonymous_events(auth_client):
    _, client, user_id = auth_client

    assert perform_login(
        client,
        password="Incorrect-password",
    ).status_code == 401

    assert perform_login(client).status_code == 200

    response = client.get(SECURITY_URL)

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["actor_user_id"] == user_id
    assert data["items"][0]["outcome"] == "success"


def test_account_security_history_isolation(auth_client):
    app, client, first_user_id = auth_client

    assert perform_login(client).status_code == 200

    with app.state.session_factory() as db:
        second_user = create_account(
            db,
            AccountCreate(
                email="second@example.com",
                display_name="Second User",
                password=PASSWORD,
            ),
        )

        second_user_id = second_user.id

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "second@example.com",
            "password": PASSWORD,
        },
        headers=HEADERS,
    )

    assert response.status_code == 200

    history = client.get(SECURITY_URL).json()

    assert history["total"] == 1

    for event in history["items"]:
        assert event["actor_user_id"] == second_user_id
        assert event["actor_user_id"] != first_user_id


def test_security_event_pagination(auth_client):
    _, client, _ = auth_client

    assert perform_login(client).status_code == 200
    assert perform_login(client).status_code == 200

    first = client.get(
        SECURITY_URL,
        params={"limit": 1, "offset": 0},
    ).json()

    second = client.get(
        SECURITY_URL,
        params={"limit": 1, "offset": 1},
    ).json()

    assert first["total"] == 2
    assert second["total"] == 2
    assert len(first["items"]) == 1
    assert len(second["items"]) == 1

    assert first["items"][0]["id"] != (
        second["items"][0]["id"]
    )

    assert first["items"][0]["occurred_at"] >= (
        second["items"][0]["occurred_at"]
    )


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
    ],
)
def test_invalid_pagination(auth_client, params):
    _, client, _ = auth_client

    assert perform_login(client).status_code == 200

    assert client.get(
        SECURITY_URL,
        params=params,
    ).status_code == 422


def test_security_events_exclude_secrets(auth_client):
    app, client, _ = auth_client

    assert perform_login(client).status_code == 200

    token = client.cookies.get(
        "exitdrill_session"
    )

    response = client.get(SECURITY_URL)

    assert response.status_code == 200
    assert PASSWORD not in response.text
    assert EMAIL not in response.text
    assert token not in response.text

    events = stored_events(app)

    columns = set(
        AccountSecurityEvent.__table__.columns.keys()
    )

    assert columns == {
        "id",
        "actor_user_id",
        "action",
        "outcome",
        "status_code",
        "occurred_at",
    }

    assert len(events) == 1


def test_history_read_does_not_create_event(auth_client):
    app, client, _ = auth_client

    assert perform_login(client).status_code == 200

    assert client.get(SECURITY_URL).status_code == 200
    assert client.get(SECURITY_URL).status_code == 200

    assert len(stored_events(app)) == 1
