import logging

from starlette.concurrency import run_in_threadpool

from backend.app.security_event_models import (
    AccountSecurityEvent,
)


logger = logging.getLogger(__name__)


SECURITY_ROUTES = {
    "/api/v1/auth/login": "auth.login",
    "/api/v1/auth/logout": "auth.logout",
}


class SecurityEventMiddleware:
    def __init__(self, app, session_factory):
        self.app = app
        self.session_factory = session_factory

    def persist_event(
        self,
        scope,
        action,
        status_code,
    ):
        state = scope.get("state", {})

        actor_id = None

        if 200 <= status_code < 300:
            actor_id = state.get(
                "security_actor_id"
            )

            # Successful authentication events
            # must have an established identity.
            if not actor_id:
                return

            outcome = "success"

        elif status_code in {401, 403, 429}:
            outcome = "denied"

        elif status_code >= 400:
            outcome = "failed"

        else:
            return

        try:
            with self.session_factory() as db:
                event = AccountSecurityEvent(
                    actor_user_id=actor_id,
                    action=action,
                    outcome=outcome,
                    status_code=status_code,
                )

                db.add(event)
                db.commit()

        except Exception:
            logger.error(
                "Account security event could not be recorded."
            )

    async def __call__(
        self,
        scope,
        receive,
        send,
    ):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        if scope.get("method") != "POST":
            await self.app(scope, receive, send)
            return

        action = SECURITY_ROUTES.get(
            scope.get("path", "")
        )

        if action is None:
            await self.app(scope, receive, send)
            return

        recorded = False

        async def record(status_code):
            nonlocal recorded

            if recorded:
                return

            recorded = True

            await run_in_threadpool(
                self.persist_event,
                scope,
                action,
                status_code,
            )

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                await record(message["status"])

            await send(message)

        try:
            await self.app(
                scope,
                receive,
                send_wrapper,
            )

        except Exception:
            await record(500)
            raise
