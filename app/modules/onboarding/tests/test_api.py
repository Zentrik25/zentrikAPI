from __future__ import annotations

import uuid

import pytest

from app.modules.onboarding.domain.entities import OnboardingState
from app.modules.onboarding.domain.meta_gateway import MetaIntegrationError
from app.modules.onboarding.infrastructure.models import OnboardingSessionModel


def _start(client, auth_headers, seed_workspace):
    """Helper: call POST /start and return the response JSON."""
    resp = client.post(
        "/api/v1/onboarding/start",
        json={"workspace_id": str(seed_workspace)},
        headers=auth_headers,
    )
    return resp


def _start_data(client, auth_headers, seed_workspace):
    """Helper: call POST /start and return just the session dict."""
    resp = _start(client, auth_headers, seed_workspace)
    assert resp.status_code == 201
    return resp.json()["data"]["session"]


@pytest.mark.integration
class TestStartOnboarding:
    def test_creates_session_and_returns_201(
        self, client, auth_headers, seed_workspace
    ):
        resp = _start(client, auth_headers, seed_workspace)

        assert resp.status_code == 201
        body = resp.json()
        assert body["success"] is True
        session = body["data"]["session"]
        assert session["state"] == "started"
        assert len(session["state_token"]) >= 40
        assert session["workspace_id"] == str(seed_workspace)

    def test_returns_401_without_auth(self, client, seed_workspace):
        resp = client.post(
            "/api/v1/onboarding/start",
            json={"workspace_id": str(seed_workspace)},
        )
        assert resp.status_code == 401

    def test_returns_404_for_nonexistent_workspace(self, client, auth_headers):
        resp = client.post(
            "/api/v1/onboarding/start",
            json={"workspace_id": str(uuid.uuid4())},
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_returns_403_for_non_owner(
        self, client, other_auth_headers, seed_workspace
    ):
        resp = client.post(
            "/api/v1/onboarding/start",
            json={"workspace_id": str(seed_workspace)},
            headers=other_auth_headers,
        )
        assert resp.status_code == 403

    def test_returns_422_for_archived_workspace(
        self, client, auth_headers, session_factory, seed_user
    ):
        wid = uuid.uuid4()
        from app.modules.tenants.infrastructure.models import WorkspaceModel

        async def _seed():
            async with session_factory() as s:
                s.add(
                    WorkspaceModel(
                        id=wid,
                        name="Archived WS",
                        slug=f"archived-{wid}",
                        owner_user_id=seed_user,
                        status="archived",
                    )
                )
                await s.commit()

        import asyncio

        asyncio.get_event_loop().run_until_complete(_seed())

        resp = client.post(
            "/api/v1/onboarding/start",
            json={"workspace_id": str(wid)},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_supersedes_existing_active_session(
        self, client, auth_headers, seed_workspace
    ):
        first = _start_data(client, auth_headers, seed_workspace)
        assert first["state"] == "started"

        second = _start_data(client, auth_headers, seed_workspace)
        assert second["state"] == "started"

        # The first session should now be failed
        resp = client.get(
            f"/api/v1/onboarding/status?workspace_id={seed_workspace}",
            headers=auth_headers,
        )
        latest = resp.json()["data"]["session"]
        assert latest["state"] == "started"
        assert latest["id"] == second["id"]


@pytest.mark.integration
class TestCompleteOnboarding:
    def test_completes_full_flow_and_returns_200(
        self, client, auth_headers, seed_workspace
    ):
        session = _start_data(client, auth_headers, seed_workspace)
        state_token = session["state_token"]

        resp = client.post(
            "/api/v1/onboarding/callback",
            json={
                "state_token": state_token,
                "code": "fb-auth-code-123",
                "redirect_uri": "https://app.zentrik.ai/onboarding/callback",
                "phone_number_id": "123456789",
            },
            headers=auth_headers,
        )

        assert resp.status_code == 200
        body = resp.json()
        assert body["success"] is True
        s = body["data"]["session"]
        assert s["state"] == "completed"
        assert s["waba_id"] is not None
        assert s["business_id"] is not None
        assert s["phone_number_id"] == "123456789"
        assert s["error_code"] is None

    def test_returns_404_for_invalid_state_token(
        self, client, auth_headers
    ):
        resp = client.post(
            "/api/v1/onboarding/callback",
            json={
                "state_token": "nonexistent-token-value-12345678",
                "code": "fb-code",
                "redirect_uri": "https://example.com/cb",
                "phone_number_id": "111",
            },
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_returns_403_when_actor_differs_from_initiator(
        self, client, auth_headers, other_auth_headers, seed_workspace
    ):
        session = _start_data(client, auth_headers, seed_workspace)

        resp = client.post(
            "/api/v1/onboarding/callback",
            json={
                "state_token": session["state_token"],
                "code": "fb-code",
                "redirect_uri": "https://example.com/cb",
                "phone_number_id": "111",
            },
            headers=other_auth_headers,
        )
        assert resp.status_code == 403

    def test_returns_422_for_terminal_session(
        self, client, auth_headers, seed_workspace
    ):
        session = _start_data(client, auth_headers, seed_workspace)

        # Complete it once
        client.post(
            "/api/v1/onboarding/callback",
            json={
                "state_token": session["state_token"],
                "code": "fb-code",
                "redirect_uri": "https://example.com/cb",
                "phone_number_id": "111",
            },
            headers=auth_headers,
        )

        # Try to complete again
        resp = client.post(
            "/api/v1/onboarding/callback",
            json={
                "state_token": session["state_token"],
                "code": "fb-code-2",
                "redirect_uri": "https://example.com/cb",
                "phone_number_id": "222",
            },
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_returns_422_for_expired_session(
        self, client, auth_headers, seed_workspace, db_session
    ):
        import asyncio
        from datetime import datetime, timedelta, timezone

        # Start onboarding to get a session in the DB
        session = _start_data(client, auth_headers, seed_workspace)

        # Manually expire it by updating the DB
        async def _expire():
            from sqlalchemy import update

            await db_session.execute(
                update(OnboardingSessionModel)
                .where(OnboardingSessionModel.state_token == session["state_token"])
                .values(expires_at=datetime.now(timezone.utc) - timedelta(minutes=1))
            )
            await db_session.commit()

        asyncio.get_event_loop().run_until_complete(_expire())

        resp = client.post(
            "/api/v1/onboarding/callback",
            json={
                "state_token": session["state_token"],
                "code": "fb-code",
                "redirect_uri": "https://example.com/cb",
                "phone_number_id": "111",
            },
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_returns_502_when_meta_fails(
        self, client, auth_headers, seed_workspace, session_factory
    ):
        from app.bootstrap.app_factory import create_app
        from app.modules.onboarding.api.router import get_meta_gateway
        from app.modules.onboarding.tests.fake_meta_gateway import FakeMetaGateway
        from app.shared.api.deps import get_db_session as real_get_db

        app = create_app()
        failing_meta = FakeMetaGateway(
            raise_on_exchange=MetaIntegrationError(
                code="meta_down", message="Meta API unavailable"
            )
        )

        async def _override_db():
            async with session_factory() as s:
                try:
                    yield s
                    await s.commit()
                except Exception:
                    await s.rollback()
                    raise

        app.dependency_overrides[real_get_db] = _override_db
        app.dependency_overrides[get_meta_gateway] = lambda: failing_meta

        from fastapi.testclient import TestClient

        tc = TestClient(app)

        try:
            # Start via the failing client
            resp = tc.post(
                "/api/v1/onboarding/start",
                json={"workspace_id": str(seed_workspace)},
                headers=auth_headers,
            )
            assert resp.status_code == 201
            state_token = resp.json()["data"]["session"]["state_token"]

            resp = tc.post(
                "/api/v1/onboarding/callback",
                json={
                    "state_token": state_token,
                    "code": "fb-code",
                    "redirect_uri": "https://example.com/cb",
                    "phone_number_id": "111",
                },
                headers=auth_headers,
            )
            assert resp.status_code == 502
        finally:
            app.dependency_overrides.clear()


@pytest.mark.integration
class TestGetOnboardingStatus:
    def test_returns_session_for_valid_workspace(
        self, client, auth_headers, seed_workspace
    ):
        _start_data(client, auth_headers, seed_workspace)

        resp = client.get(
            f"/api/v1/onboarding/status?workspace_id={seed_workspace}",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["success"] is True
        s = body["data"]["session"]
        assert s["state"] == "started"
        assert s["workspace_id"] == str(seed_workspace)
        # Status response must not leak the state token
        assert "state_token" not in s

    def test_returns_404_when_no_session_exists(
        self, client, auth_headers, seed_workspace
    ):
        resp = client.get(
            f"/api/v1/onboarding/status?workspace_id={seed_workspace}",
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_returns_404_for_nonexistent_workspace(self, client, auth_headers):
        resp = client.get(
            f"/api/v1/onboarding/status?workspace_id={uuid.uuid4()}",
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_returns_403_for_non_owner(
        self, client, other_auth_headers, seed_workspace
    ):
        resp = client.get(
            f"/api/v1/onboarding/status?workspace_id={seed_workspace}",
            headers=other_auth_headers,
        )
        assert resp.status_code == 403


@pytest.mark.integration
class TestFullOnboardingFlow:
    """End-to-end journey through the complete onboarding state machine."""

    def test_full_lifecycle_start_to_completed(
        self, client, auth_headers, seed_workspace
    ):
        # 1. Start
        session = _start_data(client, auth_headers, seed_workspace)
        assert session["state"] == OnboardingState.STARTED.value

        # 2. Status shows started
        resp = client.get(
            f"/api/v1/onboarding/status?workspace_id={seed_workspace}",
            headers=auth_headers,
        )
        assert resp.json()["data"]["session"]["state"] == "started"

        # 3. Complete
        resp = client.post(
            "/api/v1/onboarding/callback",
            json={
                "state_token": session["state_token"],
                "code": "fb-auth-code",
                "redirect_uri": "https://app.zentrik.ai/callback",
                "phone_number_id": "9988776655",
            },
            headers=auth_headers,
        )
        assert resp.status_code == 200
        completed = resp.json()["data"]["session"]
        assert completed["state"] == OnboardingState.COMPLETED.value
        assert completed["waba_id"] is not None
        assert completed["business_id"] is not None
        assert completed["phone_number_id"] == "9988776655"

        # 4. Status reflects completed
        resp = client.get(
            f"/api/v1/onboarding/status?workspace_id={seed_workspace}",
            headers=auth_headers,
        )
        assert resp.json()["data"]["session"]["state"] == "completed"
