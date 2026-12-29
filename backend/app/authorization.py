from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from backend.app.auth_api import get_current_user
from backend.app.auth_models import UserAccount
from backend.app.auth_security import require_trusted_origin
from backend.app.database import get_session
from backend.app.membership_models import WorkspaceMembership


PUBLIC_OR_SELF_PROTECTED_ROUTES = {
    ("GET", "/api/v1/health"),
    ("POST", "/api/v1/auth/login"),
    ("GET", "/api/v1/auth/me"),
    ("POST", "/api/v1/auth/logout"),
    ("GET", "/api/v1/auth/security-events"),
}

WORKSPACE_COLLECTION = "/api/v1/workspaces"

WORKSPACE_ROUTE_PREFIX = (
    "/api/v1/workspaces/{workspace_id}"
)


def authorize_request(
    request: Request,
    db: Session = Depends(get_session),
) -> UserAccount | None:
    route = request.scope.get("route")
    route_path = getattr(route, "path", "")
    method = request.method.upper()

    if (
        method,
        route_path,
    ) in PUBLIC_OR_SELF_PROTECTED_ROUTES:

        # Authentication endpoints enforce their
        # own authentication and origin rules.
        return None

    is_collection = (
        route_path == WORKSPACE_COLLECTION
        and method in {"GET", "POST"}
    )

    is_workspace_resource = (
        route_path == WORKSPACE_ROUTE_PREFIX
        or route_path.startswith(
            WORKSPACE_ROUTE_PREFIX + "/"
        )
    )

    if not is_collection and not is_workspace_resource:
        raise HTTPException(
            status_code=403,
            detail="Access denied.",
        )

    user = get_current_user(request, db)

    request.state.audit_actor_id = user.id
    request.state.audit_route = getattr(
        request.scope.get("route"), "path", ""
    )

    if method not in {"GET", "HEAD", "OPTIONS"}:
        require_trusted_origin(request)

    if is_collection:
        return user

    workspace_id = request.path_params.get(
        "workspace_id"
    )

    if not isinstance(workspace_id, str):
        raise HTTPException(
            status_code=404,
            detail="Workspace not found.",
        )

    membership = db.get(
        WorkspaceMembership,
        (workspace_id, user.id),
    )

    if membership is None:
        raise HTTPException(
            status_code=404,
            detail="Workspace not found.",
        )


    from backend.app.permissions import (
        ROLE_PERMISSIONS,
        ROUTE_PERMISSIONS,
        effective_role,
    )

    request.state.audit_workspace_id = membership.workspace_id

    required_permission = ROUTE_PERMISSIONS.get((
        request.method.upper(),
        getattr(request.scope.get("route"), "path", ""),
    ))

    role = effective_role(db, membership)
    request.state.audit_actor_role = role

    if (
        required_permission is None
        or required_permission not in
        ROLE_PERMISSIONS.get(role, frozenset())
    ):
        raise HTTPException(
            status_code=403,
            detail="Insufficient workspace permissions.",
        )

    return user


def require_business_user(
    user: UserAccount | None = Depends(
        authorize_request
    ),
) -> UserAccount:
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required.",
        )

    return user
