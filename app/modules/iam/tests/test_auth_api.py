from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient

from app.bootstrap.app_factory import create_app
from app.shared.api.deps import get_db_session, get_redis_blacklist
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
    app.dependency_overrides[get_redis_blacklist] = _override_redis
    tc = TestClient(app, raise_server_exceptions=False)
    try:
        yield tc
    finally:
        app.dependency_overrides.clear()


def _run_async(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


@pytest.mark.integration
class TestLoginCookies:
    def test_login_sets_both_cookies(self, client, seed_user) -> None:
        r = client.post(
            "/api/v1/auth/login",
            json={"email": "user@example.com", "password": "Str0ng!Pass"},
        )
        assert r.status_code == 200
        cookies = r.cookies
        assert "access_token" in cookies
        assert "refresh_token" in cookies
        assert cookies["access_token"] != ""
        assert cookies["refresh_token"] != ""

    def test_login_cookies_are_httponly(self, client, seed_user) -> None:
        r = client.post(
            "/api/v1/auth/login",
            json={"email": "user@example.com", "password": "Str0ng!Pass"},
        )
        assert r.status_code == 200
        # httponly cookies are set with path=/api/v1, samesite=strict
        set_cookies = [v for k, v in r.headers.multi_items() if k.lower() == "set-cookie"]
        assert len(set_cookies) >= 2
        access_found = False
        refresh_found = False
        for sc in set_cookies:
            if sc.startswith("access_token="):
                access_found = True
                assert "HttpOnly" in sc
                assert "Path=/api/v1" in sc
                assert "SameSite=strict" in sc
            elif sc.startswith("refresh_token="):
                refresh_found = True
                assert "HttpOnly" in sc
                assert "Path=/api/v1" in sc
                assert "SameSite=strict" in sc
        assert access_found and refresh_found

    def test_login_body_has_no_tokens(self, client, seed_user) -> None:
        """Tokens are delivered via HttpOnly cookies, not the JSON body."""
        r = client.post(
            "/api/v1/auth/login",
            json={"email": "user@example.com", "password": "Str0ng!Pass"},
        )
        assert r.status_code == 200
        body = r.json()
        assert "user" in body["data"]
        assert body["data"]["user"]["email"] == "user@example.com"
        # Tokens must NOT be in the JSON body.
        assert "access_token" not in body["data"]
        assert "refresh_token" not in body["data"]

    def test_mobile_token_endpoint(self, client, seed_user) -> None:
        """POST /auth/token with client_type=mobile returns tokens in body."""
        r = client.post(
            "/api/v1/auth/token",
            json={
                "email": "user@example.com",
                "password": "Str0ng!Pass",
                "client_type": "mobile",
            },
        )
        assert r.status_code == 200
        body = r.json()
        assert body["data"]["access_token"]
        assert body["data"]["refresh_token"]
        assert body["data"]["user"]["email"] == "user@example.com"

    def test_login_invalid_credentials_returns_401(self, client, seed_user) -> None:
        r = client.post(
            "/api/v1/auth/login",
            json={"email": "user@example.com", "password": "WrongPass1"},
        )
        assert r.status_code == 401

    def test_login_nonexistent_user_returns_401(self, client) -> None:
        r = client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": "Str0ng!Pass"},
        )
        assert r.status_code == 401


@pytest.mark.integration
class TestRefreshCookies:
    def test_refresh_from_body_still_works(self, client, seed_user) -> None:
        """Native mobile refresh: send refresh_token in body, get tokens in body."""
        login_r = client.post(
            "/api/v1/auth/token",
            json={
                "email": "user@example.com",
                "password": "Str0ng!Pass",
                "client_type": "mobile",
            },
        )
        refresh_token = login_r.json()["data"]["refresh_token"]

        r = client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        assert r.status_code == 200
        body = r.json()
        assert body["data"]["access_token"]
        assert body["data"]["refresh_token"]

    def test_refresh_from_cookie(self, client, seed_user) -> None:
        """Refresh using the refresh_token cookie — tokens stay cookie-only."""
        login_r = client.post(
            "/api/v1/auth/login",
            json={"email": "user@example.com", "password": "Str0ng!Pass"},
        )
        refresh_cookie = login_r.cookies["refresh_token"]

        r = client.post(
            "/api/v1/auth/refresh",
            cookies={"refresh_token": refresh_cookie},
        )
        assert r.status_code == 200
        # Cookie-based refresh: data is null (tokens in cookies, not body).
        body = r.json()
        assert body["data"] is None

    def test_refresh_sets_new_cookies(self, client, seed_user) -> None:
        """After refresh, the response should set new access_token and refresh_token cookies."""
        login_r = client.post(
            "/api/v1/auth/login",
            json={"email": "user@example.com", "password": "Str0ng!Pass"},
        )
        refresh_cookie = login_r.cookies["refresh_token"]

        r = client.post(
            "/api/v1/auth/refresh",
            cookies={"refresh_token": refresh_cookie},
        )
        assert r.status_code == 200
        assert "access_token" in r.cookies
        assert "refresh_token" in r.cookies

    def test_refresh_missing_token_returns_401(self, client) -> None:
        r = client.post("/api/v1/auth/refresh")
        assert r.status_code == 401


@pytest.mark.integration
class TestLogoutCookies:
    def test_logout_clears_cookies(self, client, seed_user) -> None:
        login_r = client.post(
            "/api/v1/auth/login",
            json={"email": "user@example.com", "password": "Str0ng!Pass"},
        )
        access_cookie = login_r.cookies["access_token"]

        r = client.post(
            "/api/v1/auth/logout",
            cookies={"access_token": access_cookie},
        )
        assert r.status_code == 200

        # Cookies should be cleared (empty value or expired)
        set_cookies = [v for k, v in r.headers.multi_items() if k.lower() == "set-cookie"]
        cleared_access = False
        cleared_refresh = False
        for sc in set_cookies:
            if sc.startswith("access_token="):
                cleared_access = True
                assert 'Max-Age=0' in sc or 'access_token="";' in sc
            elif sc.startswith("refresh_token="):
                cleared_refresh = True
                assert 'Max-Age=0' in sc or 'refresh_token="";' in sc
        assert cleared_access and cleared_refresh

    def test_logout_with_refresh_token_body_revokes(self, client, seed_user) -> None:
        """Logout with refresh_token in body should revoke it."""
        login_r = client.post(
            "/api/v1/auth/token",
            json={
                "email": "user@example.com",
                "password": "Str0ng!Pass",
                "client_type": "mobile",
            },
        )
        resp_body = login_r.json()
        access_token = resp_body["data"]["access_token"]
        refresh_token = resp_body["data"]["refresh_token"]

        r = client.post(
            "/api/v1/auth/logout",
            json={"refresh_token": refresh_token},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert r.status_code == 200

        # Refresh token should now be revoked — reuse should fail
        r2 = client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        assert r2.status_code == 401

    def test_logout_with_refresh_cookie_revokes(self, client, seed_user) -> None:
        """Logout reads refresh_token from cookie and revokes it."""
        login_r = client.post(
            "/api/v1/auth/login",
            json={"email": "user@example.com", "password": "Str0ng!Pass"},
        )
        access_cookie = login_r.cookies["access_token"]
        refresh_cookie = login_r.cookies["refresh_token"]

        r = client.post(
            "/api/v1/auth/logout",
            cookies={"access_token": access_cookie, "refresh_token": refresh_cookie},
        )
        assert r.status_code == 200

        # Refresh token from cookie should now be revoked
        r2 = client.post(
            "/api/v1/auth/refresh",
            cookies={"refresh_token": refresh_cookie},
        )
        assert r2.status_code == 401


@pytest.mark.integration
class TestAccessTokenSource:
    def test_me_with_cookie(self, client, seed_user) -> None:
        """Authenticated endpoint works with cookie (no Authorization header)."""
        login_r = client.post(
            "/api/v1/auth/login",
            json={"email": "user@example.com", "password": "Str0ng!Pass"},
        )
        access_cookie = login_r.cookies["access_token"]

        r = client.get(
            "/api/v1/auth/me",
            cookies={"access_token": access_cookie},
        )
        assert r.status_code == 200
        assert r.json()["data"]["user"]["email"] == "user@example.com"

    def test_me_with_header(self, client, seed_user) -> None:
        """Authenticated endpoint still works with Authorization header."""
        login_r = client.post(
            "/api/v1/auth/token",
            json={
                "email": "user@example.com",
                "password": "Str0ng!Pass",
                "client_type": "mobile",
            },
        )
        access_token = login_r.json()["data"]["access_token"]

        r = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert r.status_code == 200
        assert r.json()["data"]["user"]["email"] == "user@example.com"

    def test_me_without_any_token_returns_401(self, client) -> None:
        r = client.get("/api/v1/auth/me")
        assert r.status_code == 401

    def test_me_with_invalid_cookie_returns_401(self, client) -> None:
        r = client.get(
            "/api/v1/auth/me",
            cookies={"access_token": "not-a-valid-jwt"},
        )
        assert r.status_code == 401
