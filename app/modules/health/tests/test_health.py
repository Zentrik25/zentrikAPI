from __future__ import annotations

import os

# Force-set env vars BEFORE create_app imports cached settings.
os.environ["JWT_SECRET_KEY"] = "test-secret-health"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["TRUSTED_HOSTS"] = '["localhost","127.0.0.1","testserver"]'
os.environ["APP_ENV"] = "testing"

from app.shared.kernel.config import get_settings

# Invalidate any previously cached settings so the env overrides take effect.
get_settings.cache_clear()

import pytest
from httpx import ASGITransport, AsyncClient

from app.bootstrap.app_factory import create_app


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


@pytest.mark.asyncio
async def test_health_returns_200(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True


@pytest.mark.asyncio
async def test_ready_returns_200(client):
    resp = await client.get("/ready")
    assert resp.status_code in (200, 503)  # DB/Redis may not be reachable in test
    data = resp.json()
    assert "data" in data
    assert "database" in data["data"]


@pytest.mark.asyncio
async def test_health_response_structure(client):
    resp = await client.get("/health")
    data = resp.json()
    assert "success" in data
    assert "message" in data
    assert "data" in data


@pytest.mark.asyncio
async def test_openapi_schema_accessible(client):
    resp = await client.get("/openapi.json")
    assert resp.status_code == 200
    schema = resp.json()
    assert "openapi" in schema
    assert "paths" in schema
    assert "/health" in schema["paths"]


@pytest.mark.asyncio
async def test_docs_accessible_in_dev(client):
    resp = await client.get("/docs")
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_404_returns_envelope(client):
    resp = await client.get("/nonexistent-path")
    assert resp.status_code == 404
    data = resp.json()
    assert data["success"] is False
    assert "error_code" in data


@pytest.mark.asyncio
async def test_405_method_not_allowed(client):
    resp = await client.patch("/health")
    assert resp.status_code == 405
    data = resp.json()
    assert data["success"] is False
