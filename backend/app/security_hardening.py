import hashlib
import hmac
import math
import os
import secrets
import time

from collections import deque
from threading import Lock
from typing import Callable

from fastapi import HTTPException
from starlette.datastructures import MutableHeaders

from backend.app.auth_security import get_auth_settings


class LoginRateLimiter:
    def __init__(
        self,
        account_limit: int = 10,
        peer_limit: int = 40,
        global_limit: int = 100,
        window_seconds: int = 60,
        clock: Callable[[], float] = time.monotonic,
    ):
        if min(
            account_limit,
            peer_limit,
            global_limit,
            window_seconds,
        ) < 1:
            raise ValueError("Invalid rate limit configuration.")

        self.account_limit = account_limit
        self.peer_limit = peer_limit
        self.global_limit = global_limit
        self.window_seconds = window_seconds
        self.clock = clock

        self._lock = Lock()
        self._salt = secrets.token_bytes(32)
        self._buckets: dict[str, deque[float]] = {}

    def _key(self, category: str, value: str) -> str:
        digest = hmac.new(
            self._salt,
            value.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        return f"{category}:{digest}"

    def reserve(
        self,
        email: str,
        peer: str,
    ) -> int | None:
        with self._lock:
            now = self.clock()
            cutoff = now - self.window_seconds

            for key in list(self._buckets):
                bucket = self._buckets[key]

                while bucket and bucket[0] <= cutoff:
                    bucket.popleft()

                if not bucket:
                    del self._buckets[key]

            limits = (
                (
                    self._key(
                        "account",
                        email.casefold(),
                    ),
                    self.account_limit,
                ),
                (
                    self._key("peer", peer),
                    self.peer_limit,
                ),
                ("global", self.global_limit),
            )

            retry_after = 0

            for key, limit in limits:
                bucket = self._buckets.get(key)

                if bucket and len(bucket) >= limit:
                    remaining = math.ceil(
                        bucket[0]
                        + self.window_seconds
                        - now
                    )

                    retry_after = max(
                        retry_after,
                        remaining,
                        1,
                    )

            if retry_after:
                return retry_after

            for key, _ in limits:
                self._buckets.setdefault(
                    key, deque()
                ).append(now)

            return None


def validate_runtime_configuration() -> None:
    mode = os.getenv(
        "EXITDRILL_ENV",
        "development",
    ).strip().lower()

    if mode not in {
        "development",
        "test",
        "production",
    }:
        raise RuntimeError(
            "Invalid EXITDRILL_ENV configuration."
        )

    if mode != "production":
        return

    if os.getenv(
        "EXITDRILL_ALLOW_INSECURE_LOCAL_AUTH"
    ) == "1":
        raise RuntimeError(
            "Insecure local authentication is forbidden "
            "in production mode."
        )

    try:
        settings = get_auth_settings()

    except HTTPException:
        raise RuntimeError(
            "Production authentication configuration "
            "is invalid."
        ) from None

    if not settings.secure_cookie:
        raise RuntimeError(
            "Production authentication requires HTTPS."
        )


class SecurityHeadersMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or not scope.get("path", "").startswith(
                "/api/v1/"
            )
        ):
            await self.app(scope, receive, send)
            return

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(
                    scope=message
                )

                headers["Cache-Control"] = "no-store"
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "no-referrer"

                headers["Content-Security-Policy"] = (
                    "frame-ancestors 'none'; "
                    "base-uri 'none'"
                )

                headers["Permissions-Policy"] = (
                    "camera=(), microphone=(), "
                    "geolocation=()"
                )

            await send(message)

        await self.app(
            scope,
            receive,
            send_wrapper,
        )
