import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.auth_models import (
    LoginSession,
    UserAccount,
)
from backend.app.auth_schemas import AccountCreate
from backend.app.auth_security import (
    create_account,
    hash_session_token,
)
from backend.app.main import create_app


ORIGIN = "http://127.0.0.1:5173"

HEADERS = {
    "Origin": ORIGIN,
    "X-ExitDrill-Request": "1",
}

EMAIL = "demo@example.com"
PASSWORD = "Example-test-password-2026!"


@pytest.fixture
def auth_client(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "EXITDRILL_AUTH_ORIGIN",
        ORIGIN,
    )

    monkeypatch.setenv(
        "EXITDRILL_ALLOW_INSECURE_LOCAL_AUTH",
        "1",
    )

    app = create_app(
        f"sqlite:///{tmp_path / 'auth.sqlite3'}"
    )

    with TestClient(app) as client:
        with app.state.session_factory() as db:
            user = create_account(
                db,
                AccountCreate(
                    email=EMAIL,
                    display_name="Demo User",
                    password=PASSWORD,
                ),
            )

            user_id = user.id

        yield app, client, user_id


def perform_login(client, password=PASSWORD):
    return client.post(
        "/api/v1/auth/login",
        json={
            "email": EMAIL,
            "password": password,
        },
        headers=HEADERS,
    )


def test_password_not_stored_in_plaintext(auth_client):
    app, _, user_id = auth_client

    with app.state.session_factory() as db:
        user = db.get(UserAccount, user_id)

        assert user.password_hash != PASSWORD
        assert user.password_hash.startswith("$argon2id$")


def test_login_and_current_user(auth_client):
    _, client, user_id = auth_client

    response = perform_login(client)

    assert response.status_code == 200
    assert response.json()["id"] == user_id
    assert "password_hash" not in response.json()

    cookie = response.headers["set-cookie"].lower()

    assert "httponly" in cookie
    assert "samesite=strict" in cookie

    me = client.get("/api/v1/auth/me")

    assert me.status_code == 200
    assert me.json()["email"] == EMAIL


def test_invalid_password(auth_client):
    _, client, _ = auth_client

    response = perform_login(
        client,
        password="Incorrect-password",
    )

    assert response.status_code == 401
    assert "set-cookie" not in response.headers


def test_unknown_user(auth_client):
    _, client, _ = auth_client

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "unknown@example.com",
            "password": PASSWORD,
        },
        headers=HEADERS,
    )

    assert response.status_code == 401
    assert response.json()["detail"] == (
        "Invalid email or password."
    )


def test_current_user_requires_session(auth_client):
    _, client, _ = auth_client

    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401


def test_untrusted_origin_is_rejected(auth_client):
    _, client, _ = auth_client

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


def test_missing_request_header_is_rejected(auth_client):
    _, client, _ = auth_client

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": EMAIL,
            "password": PASSWORD,
        },
        headers={"Origin": ORIGIN},
    )

    assert response.status_code == 403


def test_session_token_is_hashed(auth_client):
    app, client, _ = auth_client

    assert perform_login(client).status_code == 200

    raw_token = client.cookies.get(
        "exitdrill_session"
    )

    with app.state.session_factory() as db:
        session = db.scalar(select(LoginSession))

        assert session.token_hash != raw_token
        assert session.token_hash == hash_session_token(
            raw_token
        )


def test_logout_revokes_server_session(auth_client):
    app, client, _ = auth_client

    assert perform_login(client).status_code == 200

    token = client.cookies.get("exitdrill_session")
    digest = hash_session_token(token)

    response = client.post(
        "/api/v1/auth/logout",
        headers=HEADERS,
    )

    assert response.status_code == 204

    with app.state.session_factory() as db:
        assert db.get(LoginSession, digest) is None

    client.cookies.set(
        "exitdrill_session",
        token,
    )

    assert client.get(
        "/api/v1/auth/me"
    ).status_code == 401


def test_expired_session(auth_client):
    app, client, _ = auth_client

    assert perform_login(client).status_code == 200

    with app.state.session_factory() as db:
        session = db.scalar(select(LoginSession))
        session.expires_at = int(time.time()) - 1
        db.commit()

    assert client.get(
        "/api/v1/auth/me"
    ).status_code == 401


def test_disabled_account(auth_client):
    app, client, user_id = auth_client

    assert perform_login(client).status_code == 200

    with app.state.session_factory() as db:
        user = db.get(UserAccount, user_id)
        user.is_active = False
        db.commit()

    assert client.get(
        "/api/v1/auth/me"
    ).status_code == 401

    assert perform_login(client).status_code == 401


def test_secure_cookie_for_https(
    auth_client,
    monkeypatch,
):
    _, client, _ = auth_client

    monkeypatch.setenv(
        "EXITDRILL_AUTH_ORIGIN",
        "https://exitdrill.example.com",
    )

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": EMAIL,
            "password": PASSWORD,
        },
        headers={
            "Origin": "https://exitdrill.example.com",
            "X-ExitDrill-Request": "1",
        },
    )

    assert response.status_code == 200

    cookie = response.headers["set-cookie"]

    assert cookie.startswith("__Host-exitdrill_session=")
    assert "Secure" in cookie
    assert "HttpOnly" in cookie


def test_invalid_password_not_reflected(auth_client):
    _, client, _ = auth_client

    oversized_password = "secret-value-" * 100

    response = perform_login(
        client,
        password=oversized_password,
    )

    assert response.status_code == 422
    assert oversized_password not in response.text
