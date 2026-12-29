import hashlib
import os
import re
import secrets
from dataclasses import dataclass
from urllib.parse import urlsplit

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
)
from argon2.low_level import Type
from fastapi import HTTPException, Request
from sqlalchemy.orm import Session

from backend.app.auth_models import UserAccount
from backend.app.auth_schemas import AccountCreate


SESSION_TTL_SECONDS = 8 * 60 * 60

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=32768,
    parallelism=1,
    type=Type.ID,
)


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(
    password: str,
    password_hash: str,
) -> bool:
    try:
        return password_hasher.verify(
            password_hash,
            password,
        )
    except (VerificationError, InvalidHashError):
        return False


DUMMY_PASSWORD_HASH = hash_password(
    secrets.token_urlsafe(32)
)


def create_account(
    db: Session,
    payload: AccountCreate,
) -> UserAccount:
    display_name = payload.display_name.strip()

    if len(display_name) < 2:
        raise ValueError("Display name is too short.")

    account = UserAccount(
        email=str(payload.email).casefold(),
        display_name=display_name,
        password_hash=hash_password(
            payload.password.get_secret_value()
        ),
    )

    db.add(account)
    db.commit()
    db.refresh(account)

    return account


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str | None:
    if not re.fullmatch(
        r"[A-Za-z0-9_-]{43}",
        token,
    ):
        return None

    return hashlib.sha256(
        token.encode("ascii")
    ).hexdigest()


@dataclass(frozen=True)
class AuthSettings:
    origin: str
    secure_cookie: bool
    cookie_name: str


def get_auth_settings() -> AuthSettings:
    origin = os.getenv(
        "EXITDRILL_AUTH_ORIGIN",
        "",
    ).strip()

    try:
        parsed = urlsplit(origin)

        if (
            not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.path
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("Invalid origin")

        _ = parsed.port

    except ValueError:
        raise HTTPException(
            status_code=503,
            detail="Authentication configuration unavailable.",
        )

    if parsed.scheme == "https":
        return AuthSettings(
            origin=origin,
            secure_cookie=True,
            cookie_name="__Host-exitdrill_session",
        )

    allow_local = (
        os.getenv(
            "EXITDRILL_ALLOW_INSECURE_LOCAL_AUTH"
        ) == "1"
    )

    if (
        parsed.scheme == "http"
        and parsed.hostname in {
            "localhost",
            "127.0.0.1",
        }
        and allow_local
    ):
        return AuthSettings(
            origin=origin,
            secure_cookie=False,
            cookie_name="exitdrill_session",
        )

    raise HTTPException(
        status_code=503,
        detail="Authentication requires HTTPS.",
    )


def require_trusted_origin(
    request: Request,
) -> AuthSettings:
    settings = get_auth_settings()

    if (
        request.headers.get("origin")
        != settings.origin
        or request.headers.get("X-ExitDrill-Request")
        != "1"
    ):
        raise HTTPException(
            status_code=403,
            detail="Untrusted authentication request.",
        )

    return settings
