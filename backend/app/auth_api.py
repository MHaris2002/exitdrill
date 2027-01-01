import time

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
)
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.app.auth_models import (
    LoginSession,
    UserAccount,
)
from backend.app.auth_schemas import (
    LoginRequest,
    UserResponse,
)
from backend.app.auth_security import (
    DUMMY_PASSWORD_HASH,
    SESSION_TTL_SECONDS,
    generate_session_token,
    get_auth_settings,
    hash_password,
    hash_session_token,
    password_hasher,
    require_trusted_origin,
    verify_password,
)
from backend.app.database import get_session


router = APIRouter(
    prefix="/api/v1/auth",
    tags=["Authentication"],
)


def unauthenticated():
    return HTTPException(
        status_code=401,
        detail="Authentication required.",
        headers={"Cache-Control": "no-store"},
    )


def get_current_user(
    request: Request,
    db: Session = Depends(get_session),
) -> UserAccount:
    settings = get_auth_settings()

    token = request.cookies.get(
        settings.cookie_name
    )

    if not token:
        raise unauthenticated()

    digest = hash_session_token(token)

    if digest is None:
        raise unauthenticated()

    session = db.get(LoginSession, digest)

    if (
        session is None
        or session.expires_at <= int(time.time())
    ):
        raise unauthenticated()

    user = db.get(UserAccount, session.user_id)

    if user is None or not user.is_active:
        raise unauthenticated()

    return user


@router.post(
    "/login",
    response_model=UserResponse,
)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_session),
):
    settings = require_trusted_origin(request)

    email = str(payload.email).casefold()

    retry_after = request.app.state.login_limiter.reserve(
        email,
        request.client.host
        if request.client
        else "unknown",
    )

    if retry_after is not None:
        raise HTTPException(
            status_code=429,
            detail="Too many login attempts. Please try again later.",
            headers={
                "Retry-After": str(retry_after),
                "Cache-Control": "no-store",
            },
        )

    user = db.scalar(
        select(UserAccount).where(
            UserAccount.email == email
        )
    )

    candidate_hash = (
        user.password_hash
        if user is not None
        else DUMMY_PASSWORD_HASH
    )

    password = payload.password.get_secret_value()

    valid = verify_password(
        password,
        candidate_hash,
    )

    if (
        not valid
        or user is None
        or not user.is_active
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password.",
            headers={"Cache-Control": "no-store"},
        )

    if password_hasher.check_needs_rehash(
        user.password_hash
    ):
        user.password_hash = hash_password(password)

    old_token = request.cookies.get(
        settings.cookie_name
    )

    if old_token:
        old_digest = hash_session_token(old_token)

        if old_digest:
            db.execute(
                delete(LoginSession).where(
                    LoginSession.token_hash == old_digest
                )
            )

    now = int(time.time())

    db.execute(
        delete(LoginSession).where(
            LoginSession.user_id == user.id,
            LoginSession.expires_at <= now,
        )
    )

    token = generate_session_token()
    digest = hash_session_token(token)

    if digest is None:
        raise RuntimeError(
            "Session token generation failed."
        )

    session = LoginSession(
        token_hash=digest,
        user_id=user.id,
        created_at=now,
        expires_at=now + SESSION_TTL_SECONDS,
    )

    db.add(session)
    db.commit()
    db.refresh(user)

    response.set_cookie(
        key=settings.cookie_name,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=settings.secure_cookie,
        samesite="strict",
        path="/",
    )

    response.headers["Cache-Control"] = "no-store"

    request.state.security_actor_id = user.id

    return user


@router.get(
    "/me",
    response_model=UserResponse,
)
def current_user(
    response: Response,
    user: UserAccount = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "no-store"

    return user


@router.post(
    "/logout",
    status_code=204,
)
def logout(
    request: Request,
    db: Session = Depends(get_session),
):
    settings = require_trusted_origin(request)

    token = request.cookies.get(
        settings.cookie_name
    )

    if token:
        digest = hash_session_token(token)

        if digest:
            actor_id = None

            try:
                user = get_current_user(request, db)
                actor_id = user.id

            except HTTPException as exc:
                if exc.status_code != 401:
                    raise

            deleted = db.execute(
                delete(LoginSession).where(
                    LoginSession.token_hash == digest
                )
            )

            revoked = deleted.rowcount == 1

            db.commit()

            if actor_id and revoked:
                request.state.security_actor_id = actor_id

    response = Response(status_code=204)

    response.delete_cookie(
        key=settings.cookie_name,
        path="/",
        secure=settings.secure_cookie,
        httponly=True,
        samesite="strict",
    )

    response.headers["Cache-Control"] = "no-store"

    return response
