from __future__ import annotations

import uuid

import pytest


class TestCreateAgent:
    def test_create_requires_auth(self, client):
        resp = client.post(
            "/api/v1/agents",
            json={"workspace_id": str(uuid.uuid4()), "name": "Test Bot"},
        )
        assert resp.status_code == 401

    def test_create_valid_agent(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.post(
            "/api/v1/agents",
            json={
                "workspace_id": ws_id,
                "name": "Acme Support Bot",
                "tone": "friendly and helpful",
                "business_description": "We sell widgets",
                "fallback_message": "I'll hand you over to a human.",
                "handoff_message": "Connecting you now.",
                "response_style": "professional",
                "escalation_keywords": ["refund", "manager"],
                "allowed_topics": ["orders", "shipping"],
                "blocked_topics": ["politics"],
                "model": "gpt-4o-mini",
                "temperature": 0.5,
                "max_tokens": 2048,
                "auto_reply_enabled": True,
            },
            headers=auth_headers,
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["success"] is True
        agent = data["data"]["agent"]
        assert agent["name"] == "Acme Support Bot"
        assert agent["tone"] == "friendly and helpful"
        assert agent["response_style"] == "professional"
        assert agent["escalation_keywords"] == ["refund", "manager"]
        assert agent["allowed_topics"] == ["orders", "shipping"]
        assert agent["blocked_topics"] == ["politics"]
        assert agent["model"] == "gpt-4o-mini"
        assert agent["temperature"] == 0.5
        assert agent["max_tokens"] == 2048
        assert agent["auto_reply_enabled"] is True
        assert agent["is_default"] is True
        assert agent["status"] == "active"
        assert "id" in agent
        assert "created_at" in agent

    def test_create_with_defaults(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.post(
            "/api/v1/agents",
            json={"workspace_id": ws_id, "name": "Minimal Bot"},
            headers=auth_headers,
        )
        assert resp.status_code == 201
        agent = resp.json()["data"]["agent"]
        assert agent["name"] == "Minimal Bot"
        assert agent["status"] == "active"
        assert agent["fallback_message"] != ""
        assert agent["handoff_message"] != ""
        assert agent["response_style"] == "friendly"
        assert agent["model"] == "gpt-4o-mini"
        assert agent["temperature"] == 0.3
        assert agent["max_tokens"] == 1024
        assert agent["auto_reply_enabled"] is True
        assert agent["escalation_keywords"] == []
        assert agent["allowed_topics"] == []
        assert agent["blocked_topics"] == []

    def test_create_rejects_non_owner(self, client, other_auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.post(
            "/api/v1/agents",
            json={"workspace_id": ws_id, "name": "Bot"},
            headers=other_auth_headers,
        )
        assert resp.status_code == 403

    def test_create_rejects_nonexistent_workspace(self, client, auth_headers):
        resp = client.post(
            "/api/v1/agents",
            json={"workspace_id": str(uuid.uuid4()), "name": "Bot"},
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_create_rejects_empty_name(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.post(
            "/api/v1/agents",
            json={"workspace_id": ws_id, "name": ""},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_create_rejects_duplicate_workspace(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])

        r1 = client.post(
            "/api/v1/agents",
            json={"workspace_id": ws_id, "name": "First Bot"},
            headers=auth_headers,
        )
        assert r1.status_code == 201

        r2 = client.post(
            "/api/v1/agents",
            json={"workspace_id": ws_id, "name": "Second Bot"},
            headers=auth_headers,
        )
        assert r2.status_code == 409

    def test_create_validates_temperature_range(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.post(
            "/api/v1/agents",
            json={"workspace_id": ws_id, "name": "Bot", "temperature": 1.5},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_create_validates_max_tokens_positive(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.post(
            "/api/v1/agents",
            json={"workspace_id": ws_id, "name": "Bot", "max_tokens": 0},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_create_validates_business_hours_together(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.post(
            "/api/v1/agents",
            json={
                "workspace_id": ws_id,
                "name": "Bot",
                "business_hours_start": "09:00:00",
            },
            headers=auth_headers,
        )
        assert resp.status_code == 422


class TestListAgents:
    def test_list_requires_auth(self, client):
        resp = client.get(f"/api/v1/agents?workspace_id={uuid.uuid4()}")
        assert resp.status_code == 401

    def test_list_empty(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.get(
            f"/api/v1/agents?workspace_id={ws_id}",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["items"] == []

    def test_list_returns_agents(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])

        client.post(
            "/api/v1/agents",
            json={"workspace_id": ws_id, "name": "Bot One"},
            headers=auth_headers,
        )

        resp = client.get(
            f"/api/v1/agents?workspace_id={ws_id}",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        items = resp.json()["data"]["items"]
        assert len(items) == 1
        assert items[0]["name"] == "Bot One"


class TestGetAgent:
    def test_get_requires_auth(self, client):
        resp = client.get(f"/api/v1/agents/{uuid.uuid4()}?workspace_id={uuid.uuid4()}")
        assert resp.status_code == 401

    def test_get_existing_agent(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])

        created = client.post(
            "/api/v1/agents",
            json={"workspace_id": ws_id, "name": "Target Bot"},
            headers=auth_headers,
        )
        agent_id = created.json()["data"]["agent"]["id"]

        resp = client.get(
            f"/api/v1/agents/{agent_id}?workspace_id={ws_id}",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["agent"]["name"] == "Target Bot"

    def test_get_404_missing(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.get(
            f"/api/v1/agents/{uuid.uuid4()}?workspace_id={ws_id}",
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_get_cross_tenant_blocked(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])

        created = client.post(
            "/api/v1/agents",
            json={"workspace_id": ws_id, "name": "Bot"},
            headers=auth_headers,
        )
        agent_id = created.json()["data"]["agent"]["id"]

        resp = client.get(
            f"/api/v1/agents/{agent_id}?workspace_id={uuid.uuid4()}",
            headers=auth_headers,
        )
        assert resp.status_code == 404


class TestUpdateAgent:
    def test_update_requires_auth(self, client):
        resp = client.patch(
            f"/api/v1/agents/{uuid.uuid4()}?workspace_id={uuid.uuid4()}",
            json={"name": "X"},
        )
        assert resp.status_code == 401

    def test_update_name(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        created = client.post(
            "/api/v1/agents",
            json={"workspace_id": ws_id, "name": "Old Name"},
            headers=auth_headers,
        )
        agent_id = created.json()["data"]["agent"]["id"]

        resp = client.patch(
            f"/api/v1/agents/{agent_id}?workspace_id={ws_id}",
            json={"name": "New Name"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["agent"]["name"] == "New Name"

    def test_update_status_disable(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        created = client.post(
            "/api/v1/agents",
            json={"workspace_id": ws_id, "name": "Bot"},
            headers=auth_headers,
        )
        agent_id = created.json()["data"]["agent"]["id"]

        resp = client.patch(
            f"/api/v1/agents/{agent_id}?workspace_id={ws_id}",
            json={"status": "disabled"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["agent"]["status"] == "disabled"

    def test_update_status_reenable(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        created = client.post(
            "/api/v1/agents",
            json={"workspace_id": ws_id, "name": "Bot"},
            headers=auth_headers,
        )
        agent_id = created.json()["data"]["agent"]["id"]

        client.patch(
            f"/api/v1/agents/{agent_id}?workspace_id={ws_id}",
            json={"status": "disabled"},
            headers=auth_headers,
        )

        resp = client.patch(
            f"/api/v1/agents/{agent_id}?workspace_id={ws_id}",
            json={"status": "active"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["agent"]["status"] == "active"

    def test_update_toggles_auto_reply(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        created = client.post(
            "/api/v1/agents",
            json={"workspace_id": ws_id, "name": "Bot", "auto_reply_enabled": True},
            headers=auth_headers,
        )
        agent_id = created.json()["data"]["agent"]["id"]

        resp = client.patch(
            f"/api/v1/agents/{agent_id}?workspace_id={ws_id}",
            json={"auto_reply_enabled": False},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["agent"]["auto_reply_enabled"] is False

    def test_update_clear_optional_fields(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        created = client.post(
            "/api/v1/agents",
            json={
                "workspace_id": ws_id,
                "name": "Bot",
                "tone": "cheerful",
                "business_description": "A store",
            },
            headers=auth_headers,
        )
        agent_id = created.json()["data"]["agent"]["id"]
        created_agent = created.json()["data"]["agent"]
        assert created_agent["tone"] == "cheerful"
        assert created_agent["business_description"] == "A store"

        resp = client.patch(
            f"/api/v1/agents/{agent_id}?workspace_id={ws_id}",
            json={"tone": None, "business_description": None},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        updated = resp.json()["data"]["agent"]
        assert updated["tone"] is None
        assert updated["business_description"] is None

    def test_update_clear_business_hours(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        created = client.post(
            "/api/v1/agents",
            json={
                "workspace_id": ws_id,
                "name": "Bot",
                "business_hours_start": "09:00:00",
                "business_hours_end": "17:00:00",
            },
            headers=auth_headers,
        )
        agent_id = created.json()["data"]["agent"]["id"]
        assert created.json()["data"]["agent"]["business_hours_start"] == "09:00:00"

        resp = client.patch(
            f"/api/v1/agents/{agent_id}?workspace_id={ws_id}",
            json={"business_hours_start": None, "business_hours_end": None},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        updated = resp.json()["data"]["agent"]
        assert updated["business_hours_start"] is None
        assert updated["business_hours_end"] is None

    def test_update_strips_keyword_whitespace(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        created = client.post(
            "/api/v1/agents",
            json={"workspace_id": ws_id, "name": "Bot"},
            headers=auth_headers,
        )
        agent_id = created.json()["data"]["agent"]["id"]

        resp = client.patch(
            f"/api/v1/agents/{agent_id}?workspace_id={ws_id}",
            json={"escalation_keywords": ["  refund  ", "  manager  "]},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["agent"]["escalation_keywords"] == ["refund", "manager"]

    def test_update_404(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.patch(
            f"/api/v1/agents/{uuid.uuid4()}?workspace_id={ws_id}",
            json={"name": "X"},
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_update_rejects_non_owner(self, client, auth_headers, other_auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        created = client.post(
            "/api/v1/agents",
            json={"workspace_id": ws_id, "name": "Bot"},
            headers=auth_headers,
        )
        agent_id = created.json()["data"]["agent"]["id"]

        resp = client.patch(
            f"/api/v1/agents/{agent_id}?workspace_id={ws_id}",
            json={"name": "Hijacked"},
            headers=other_auth_headers,
        )
        assert resp.status_code == 403
