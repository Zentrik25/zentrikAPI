from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.bootstrap.app_factory import create_app
from app.modules.iam.infrastructure.models import PasswordResetModel
from app.shared.api.deps import get_db_session
from app.shared.cache.redis import get_redis


@pytest.fixture
def client(session_factory, mock_redis) -> TestClient:
    from collections.abc import AsyncGenerator

    app = create_app()

    async def _override_db() -> AsyncGenerator:
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    async def _override_redis():
        yield mock_redis

    app.dependency_overrides[get_db_session] = _override_db
    app.dependency_overrides[get_redis] = _override_redis
    tc = TestClient(app)
    try:
        yield tc
    finally:
        app.dependency_overrides.clear()


def _run_async(coro):
    """Run an async coroutine in the event loop and return the result."""
    return asyncio.get_event_loop().run_until_complete(coro)


@pytest.mark.integration
class TestForgotPassword:
    def test_existing_active_user(self, client, seed_user) -> None:
        r = client.post("/api/v1/auth/forgot-password", json={"email": "user@example.com"})
        assert r.status_code == 200
        data = r.json()
        assert data["success"] is True
        assert "password reset link" in data["message"].lower()

    def test_non_existent_email_returns_same_message(self, client) -> None:
        r = client.post("/api/v1/auth/forgot-password", json={"email": "noone@example.com"})
        assert r.status_code == 200
        assert "password reset link" in r.json()["message"].lower()

    def test_banned_user_returns_same_message(self, client, seed_banned_user) -> None:
        r = client.post("/api/v1/auth/forgot-password", json={"email": "banned@example.com"})
        assert r.status_code == 200
        assert "password reset link" in r.json()["message"].lower()

    def test_inactive_user_returns_same_message(self, client, seed_inactive_user) -> None:
        r = client.post("/api/v1/auth/forgot-password", json={"email": "inactive@example.com"})
        assert r.status_code == 200
        assert "password reset link" in r.json()["message"].lower()

    def test_creates_reset_record_for_valid_user(
        self, client, seed_user, session_factory
    ) -> None:
        r = client.post("/api/v1/auth/forgot-password", json={"email": "user@example.com"})
        assert r.status_code == 200

        async def _check():
            async with session_factory() as sess:
                result = await sess.execute(select(PasswordResetModel))
                return result.scalars().all()

        rows = _run_async(_check())
        assert len(rows) == 1
        assert rows[0].user_id == seed_user
        assert rows[0].used_at is None

    def test_does_not_create_record_for_unknown_email(
        self, client, session_factory
    ) -> None:
        r = client.post("/api/v1/auth/forgot-password", json={"email": "noone@example.com"})
        assert r.status_code == 200

        async def _check():
            async with session_factory() as sess:
                result = await sess.execute(select(PasswordResetModel))
                return result.scalars().all()

        rows = _run_async(_check())
        assert len(rows) == 0

    def test_missing_email_field(self, client) -> None:
        r = client.post("/api/v1/auth/forgot-password", json={})
        assert r.status_code == 422

    def test_invalid_email_format(self, client) -> None:
        r = client.post("/api/v1/auth/forgot-password", json={"email": "not-an-email"})
        assert r.status_code == 422


@pytest.mark.integration
class TestResetPassword:
    def test_valid_token_and_password(
        self, client, seed_user, seed_password_reset
    ) -> None:
        r = client.post(
            "/api/v1/auth/reset-password",
            json={"token": seed_password_reset, "new_password": "NewStr0ng!Pass"},
        )
        assert r.status_code == 200
        assert "reset" in r.json()["message"].lower()

    def test_can_login_with_new_password_after_reset(
        self, client, seed_user, seed_password_reset
    ) -> None:
        client.post(
            "/api/v1/auth/reset-password",
            json={"token": seed_password_reset, "new_password": "NewStr0ng!Pass"},
        )

        r = client.post(
            "/api/v1/auth/login",
            json={"email": "user@example.com", "password": "NewStr0ng!Pass"},
        )
        assert r.status_code == 200

    def test_cannot_login_with_old_password_after_reset(
        self, client, seed_user, seed_password_reset
    ) -> None:
        client.post(
            "/api/v1/auth/reset-password",
            json={"token": seed_password_reset, "new_password": "NewStr0ng!Pass"},
        )

        r = client.post(
            "/api/v1/auth/login",
            json={"email": "user@example.com", "password": "Str0ng!Pass"},
        )
        assert r.status_code == 401

    def test_invalid_token(self, client) -> None:
        r = client.post(
            "/api/v1/auth/reset-password",
            json={"token": "invalid.jwt.token", "new_password": "NewStr0ng!Pass"},
        )
        assert r.status_code == 401

    def test_token_cannot_be_reused(
        self, client, seed_user, seed_password_reset
    ) -> None:
        r1 = client.post(
            "/api/v1/auth/reset-password",
            json={"token": seed_password_reset, "new_password": "NewStr0ng!Pass1"},
        )
        assert r1.status_code == 200

        r2 = client.post(
            "/api/v1/auth/reset-password",
            json={"token": seed_password_reset, "new_password": "NewStr0ng!Pass2"},
        )
        assert r2.status_code == 401

    def test_weak_password_rejected(self, client, seed_password_reset) -> None:
        # Missing uppercase, digit, and special char — fails policy
        r = client.post(
            "/api/v1/auth/reset-password",
            json={"token": seed_password_reset, "new_password": "alllowercasewords"},
        )
        assert r.status_code == 409

    def test_too_short_password_rejected(self, client, seed_password_reset) -> None:
        # Fails Pydantic validation (min_length=12)
        r = client.post(
            "/api/v1/auth/reset-password",
            json={"token": seed_password_reset, "new_password": "Short1!"},
        )
        assert r.status_code == 422

    def test_password_without_uppercase_rejected(
        self, client, seed_password_reset
    ) -> None:
        r = client.post(
            "/api/v1/auth/reset-password",
            json={"token": seed_password_reset, "new_password": "nouppercasepass1!"},
        )
        assert r.status_code == 409

    def test_password_without_lowercase_rejected(
        self, client, seed_password_reset
    ) -> None:
        r = client.post(
            "/api/v1/auth/reset-password",
            json={"token": seed_password_reset, "new_password": "NOLOWERCASE123!"},
        )
        assert r.status_code == 409

    def test_password_without_digit_rejected(
        self, client, seed_password_reset
    ) -> None:
        r = client.post(
            "/api/v1/auth/reset-password",
            json={"token": seed_password_reset, "new_password": "NoDigitHerePass!"},
        )
        assert r.status_code == 409

    def test_password_without_special_char_rejected(
        self, client, seed_password_reset
    ) -> None:
        r = client.post(
            "/api/v1/auth/reset-password",
            json={"token": seed_password_reset, "new_password": "NoSpecialChar1"},
        )
        assert r.status_code == 409

    def test_sequential_characters_rejected(
        self, client, seed_password_reset
    ) -> None:
        r = client.post(
            "/api/v1/auth/reset-password",
            json={"token": seed_password_reset, "new_password": "Abcd1234!5678"},
        )
        assert r.status_code == 409

    def test_common_password_rejected(
        self, client, seed_password_reset
    ) -> None:
        r = client.post(
            "/api/v1/auth/reset-password",
            json={"token": seed_password_reset, "new_password": "Password123!"},
        )
        assert r.status_code == 409

    def test_missing_token(self, client) -> None:
        r = client.post(
            "/api/v1/auth/reset-password",
            json={"new_password": "NewStr0ng!Pass"},
        )
        assert r.status_code == 422

    def test_missing_password(self, client) -> None:
        r = client.post(
            "/api/v1/auth/reset-password",
            json={"token": "some-token"},
        )
        assert r.status_code == 422

    def test_revokes_refresh_tokens(
        self, client, seed_user, seed_password_reset
    ) -> None:
        login_r = client.post(
            "/api/v1/auth/token",
            json={
                "email": "user@example.com",
                "password": "Str0ng!Pass",
                "client_type": "mobile",
            },
        )
        assert login_r.status_code == 200
        old_refresh = login_r.json()["data"]["refresh_token"]

        client.post(
            "/api/v1/auth/reset-password",
            json={"token": seed_password_reset, "new_password": "NewStr0ng!Pass"},
        )

        r = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
        assert r.status_code == 401
