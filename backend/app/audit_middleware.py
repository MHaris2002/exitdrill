import logging
import re

from starlette.concurrency import run_in_threadpool

from backend.app.audit_actions import AUDITED_ACTIONS
from backend.app.audit_models import AuditEvent


logger = logging.getLogger("exitdrill.audit")


def safe_identifier(value):
    if (
        isinstance(value, str)
        and re.fullmatch(r"[0-9a-fA-F]{32}", value)
    ):
        return value

    return None


def outcome_for_status(status_code: int) -> str:

    if 200 <= status_code < 300:
        return "success"

    if status_code in {401, 403}:
        return "denied"

    return "failed"


class AuditMiddleware:

    def __init__(self, app, session_factory):
        self.app = app
        self.session_factory = session_factory

    def persist_event(self, scope, status_code):

        state = scope.get("state", {})

        workspace_id = safe_identifier(
            state.get("audit_workspace_id")
        )

        actor_user_id = safe_identifier(
            state.get("audit_actor_id")
        )

        actor_role = state.get(
            "audit_actor_role"
        )

        route = state.get("audit_route")

        if not workspace_id or not actor_user_id or not actor_role:
            return

        specification = AUDITED_ACTIONS.get((
            scope.get("method", "").upper(),
            route,
        ))

        if specification is None:
            return

        action, resource_type, target_parameter = specification

        target_id = safe_identifier(
            state.get("audit_target_id")
        )

        if target_id is None and target_parameter:
            target_id = safe_identifier(
                scope.get("path_params", {}).get(
                    target_parameter
                )
            )

        if resource_type == "workspace":
            target_id = workspace_id

        try:

            with self.session_factory() as db:

                event = AuditEvent(
                    workspace_id=workspace_id,
                    actor_user_id=actor_user_id,
                    actor_role=actor_role,
                    action=action,
                    resource_type=resource_type,
                    target_id=target_id,
                    outcome=outcome_for_status(status_code),
                    status_code=status_code,
                )

                db.add(event)
                db.commit()

        except Exception:

            logger.error(
                "Audit persistence failed for action=%s",
                action,
            )

    async def __call__(self, scope, receive, send):

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        recorded = False

        async def record(status_code):

            nonlocal recorded

            if recorded:
                return

            recorded = True

            state = scope.get("state", {})

            if not state.get("audit_workspace_id"):
                return

            await run_in_threadpool(
                self.persist_event,
                scope,
                status_code,
            )

        async def audited_send(message):

            if message["type"] == "http.response.start":
                await record(message["status"])

            await send(message)

        try:

            await self.app(
                scope,
                receive,
                audited_send,
            )

        except Exception:

            await record(500)
            raise
