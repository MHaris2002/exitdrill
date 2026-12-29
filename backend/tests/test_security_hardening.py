from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from backend.app.audit_models import AuditEvent
from backend.app.auth_models import LoginSession
from backend.app.maintenance import cleanup
from backend.app.security_event_models import (
    AccountSecurityEvent,
)
from backend.app.security_hardening import (
    LoginRateLimiter,
    validate_runtime_configuration,
)
from backend.tests.test_auth import (
    auth_client,
    perform_login,
)


def test_account_rate_limit():
    limiter = LoginRateLimiter(
        account_limit=2,
        peer_limit=10,
        global_limit=20,
    )

    assert limiter.reserve(
        "demo@example.com", "peer-a"
    ) is None

    assert limiter.reserve(
        "DEMO@example.com", "peer-b"
    ) is None

    assert limiter.reserve(
        "demo@example.com", "peer-c"
    ) is not None


def test_peer_rate_limit():
    limiter = LoginRateLimiter(
        account_limit=10,
        peer_limit=2,
        global_limit=20,
    )

    assert limiter.reserve(
        "first@example.com", "peer"
    ) is None

    assert limiter.reserve(
        "second@example.com", "peer"
    ) is None

    assert limiter.reserve(
        "third@example.com", "peer"
    ) is not None


def test_global_rate_limit():
    limiter = LoginRateLimiter(
        account_limit=10,
        peer_limit=10,
        global_limit=2,
    )

    assert limiter.reserve(
        "first@example.com", "peer-a"
    ) is None

    assert limiter.reserve(
        "second@example.com", "peer-b"
    ) is None

    assert limiter.reserve(
        "third@example.com", "peer-c"
    ) is not None


def test_rate_limit_expires():
    current = [0.0]

    limiter = LoginRateLimiter(
        account_limit=1,
        window_seconds=60,
        clock=lambda: current[0],
    )

    assert limiter.reserve(
        "demo@example.com", "peer"
    ) is None

    assert limiter.reserve(
        "demo@example.com", "peer"
    ) == 60

    current[0] = 61

    assert limiter.reserve(
        "demo@example.com", "peer"
    ) is None


def test_login_rate_limit_api(auth_client):
    app, client, _ = auth_client

    app.state.login_limiter = LoginRateLimiter(
        account_limit=2,
    )

    assert perform_login(
        client,
        password="incorrect-password",
    ).status_code == 401

    assert perform_login(
        client,
        password="incorrect-password",
    ).status_code == 401

    response = perform_login(client)

    assert response.status_code == 429
    assert int(response.headers["retry-after"]) > 0
    assert "set-cookie" not in response.headers

    with app.state.session_factory() as db:
        event = db.scalar(
            select(AccountSecurityEvent).where(
                AccountSecurityEvent.status_code == 429
            )
        )

        assert event is not None
        assert event.outcome == "denied"
        assert event.actor_user_id is None


@pytest.mark.parametrize(
    "path,expected_status",
    [
        ("/api/v1/health", 200),
        ("/api/v1/auth/me", 401),
    ],
)
def test_security_headers(
    auth_client,
    path,
    expected_status,
):
    _, client, _ = auth_client

    response = client.get(path)

    assert response.status_code == expected_status

    assert response.headers[
        "cache-control"
    ] == "no-store"

    assert response.headers[
        "x-content-type-options"
    ] == "nosniff"

    assert response.headers[
        "x-frame-options"
    ] == "DENY"

    assert response.headers[
        "referrer-policy"
    ] == "no-referrer"

    assert "frame-ancestors 'none'" in (
        response.headers["content-security-policy"]
    )


def test_production_rejects_insecure_auth(
    monkeypatch,
):
    monkeypatch.setenv(
        "EXITDRILL_ENV",
        "production",
    )

    monkeypatch.setenv(
        "EXITDRILL_ALLOW_INSECURE_LOCAL_AUTH",
        "1",
    )

    monkeypatch.setenv(
        "EXITDRILL_AUTH_ORIGIN",
        "http://127.0.0.1:5173",
    )

    with pytest.raises(RuntimeError):
        validate_runtime_configuration()


def test_production_accepts_https(
    monkeypatch,
):
    monkeypatch.setenv(
        "EXITDRILL_ENV",
        "production",
    )

    monkeypatch.setenv(
        "EXITDRILL_AUTH_ORIGIN",
        "https://exitdrill.example.com",
    )

    monkeypatch.delenv(
        "EXITDRILL_ALLOW_INSECURE_LOCAL_AUTH",
        raising=False,
    )

    validate_runtime_configuration()


def test_maintenance_preserves_recent_events(
    auth_client,
):
    app, client, user_id = auth_client

    assert perform_login(client).status_code == 200

    now = datetime.now(timezone.utc)

    old = (
        now - timedelta(days=100)
    ).isoformat(
        timespec="microseconds"
    ).replace("+00:00", "Z")

    with app.state.session_factory() as db:
        db.add(
            AccountSecurityEvent(
                actor_user_id=user_id,
                action="auth.login",
                outcome="success",
                status_code=200,
                occurred_at=old,
            )
        )

        db.add(
            AuditEvent(
                workspace_id="a" * 32,
                actor_user_id=user_id,
                actor_role="owner",
                action="workspace.created",
                resource_type="workspace",
                target_id="a" * 32,
                outcome="success",
                status_code=201,
                occurred_at=old,
            )
        )

        session = db.scalar(
            select(LoginSession)
        )

        session.expires_at = (
            int(now.timestamp()) - 1
        )

        db.commit()

        preview = cleanup(
            db,
            now,
            days=90,
            apply=False,
        )

        assert preview["expired_sessions"] == 1
        assert preview["workspace_audit_events"] == 1
        assert preview["account_security_events"] == 1

        assert len(db.scalars(
            select(AccountSecurityEvent)
        ).all()) == 2

        cleanup(
            db,
            now,
            days=90,
            apply=True,
        )

        db.commit()

        assert db.scalars(
            select(LoginSession)
        ).all() == []

        assert db.scalars(
            select(AuditEvent)
        ).all() == []

        remaining = db.scalars(
            select(AccountSecurityEvent)
        ).all()

        assert len(remaining) == 1
        assert remaining[0].occurred_at != old
