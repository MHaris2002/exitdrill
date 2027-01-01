import os

from contextlib import contextmanager
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.auth_models import UserAccount
from backend.app.auth_schemas import AccountCreate
from backend.app.auth_security import create_account


TEST_EMAIL = "api-tests@example.com"
TEST_PASSWORD = "ExitDrill-test-account-2026!"

TEST_ORIGIN = "http://127.0.0.1:5173"

TEST_HEADERS = {
    "Origin": TEST_ORIGIN,
    "X-ExitDrill-Request": "1",
}


@contextmanager
def authenticated_client(app, **kwargs):
    settings = {
        "EXITDRILL_AUTH_ORIGIN": TEST_ORIGIN,
        "EXITDRILL_ALLOW_INSECURE_LOCAL_AUTH": "1",
    }

    with patch.dict(os.environ, settings):
        with TestClient(app, **kwargs) as client:
            with app.state.session_factory() as db:
                user = db.scalar(
                    select(UserAccount).where(
                        UserAccount.email == TEST_EMAIL
                    )
                )

                if user is None:
                    create_account(
                        db,
                        AccountCreate(
                            email=TEST_EMAIL,
                            display_name="API Test User",
                            password=TEST_PASSWORD,
                        ),
                    )

            response = client.post(
                "/api/v1/auth/login",
                json={
                    "email": TEST_EMAIL,
                    "password": TEST_PASSWORD,
                },
                headers=TEST_HEADERS,
            )

            assert response.status_code == 200

            client.headers.update(TEST_HEADERS)

            yield client
