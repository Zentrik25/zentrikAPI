from __future__ import annotations

import uuid


class TestCreateKnowledge:
    def test_create_requires_auth(self, client):
        resp = client.post(
            "/api/v1/knowledge",
            json={"workspace_id": str(uuid.uuid4()), "title": "X", "content": "Y"},
        )
        assert resp.status_code == 401

    def test_create_valid_entry(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.post(
            "/api/v1/knowledge",
            json={
                "workspace_id": ws_id,
                "title": "Store Hours",
                "content": "Mon-Fri 9am-5pm",
                "knowledge_type": "hours",
            },
            headers=auth_headers,
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["success"] is True
        assert data["data"]["knowledge"]["title"] == "Store Hours"
        assert data["data"]["knowledge"]["knowledge_type"] == "hours"

    def test_create_rejects_non_owner(self, client, other_auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.post(
            "/api/v1/knowledge",
            json={"workspace_id": ws_id, "title": "X", "content": "Y"},
            headers=other_auth_headers,
        )
        assert resp.status_code == 403

    def test_create_validates_title_required(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.post(
            "/api/v1/knowledge",
            json={"workspace_id": ws_id, "title": "", "content": "Y"},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_create_validates_content_required(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.post(
            "/api/v1/knowledge",
            json={"workspace_id": ws_id, "title": "X", "content": ""},
            headers=auth_headers,
        )
        assert resp.status_code == 422


class TestListKnowledge:
    def test_list_requires_auth(self, client):
        resp = client.get(f"/api/v1/knowledge?workspace_id={uuid.uuid4()}")
        assert resp.status_code == 401

    def test_list_returns_active(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])

        client.post(
            "/api/v1/knowledge",
            json={"workspace_id": ws_id, "title": "FAQ 1", "content": "Answer 1", "knowledge_type": "faq"},
            headers=auth_headers,
        )
        client.post(
            "/api/v1/knowledge",
            json={"workspace_id": ws_id, "title": "Policy", "content": "Policy body", "knowledge_type": "policy"},
            headers=auth_headers,
        )

        resp = client.get(f"/api/v1/knowledge?workspace_id={ws_id}", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert len(data["items"]) == 2
        assert data["meta"]["total"] == 2

    def test_list_filters_by_type(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])

        client.post(
            "/api/v1/knowledge",
            json={"workspace_id": ws_id, "title": "FAQ", "content": "A", "knowledge_type": "faq"},
            headers=auth_headers,
        )
        client.post(
            "/api/v1/knowledge",
            json={"workspace_id": ws_id, "title": "Hours", "content": "B", "knowledge_type": "hours"},
            headers=auth_headers,
        )

        resp = client.get(
            f"/api/v1/knowledge?workspace_id={ws_id}&knowledge_type=faq",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert len(data["items"]) == 1
        assert data["items"][0]["knowledge_type"] == "faq"

    def test_list_excludes_archived(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])

        resp1 = client.post(
            "/api/v1/knowledge",
            json={"workspace_id": ws_id, "title": "Keep", "content": "A"},
            headers=auth_headers,
        )
        entry_id = resp1.json()["data"]["knowledge"]["id"]

        resp2 = client.post(
            "/api/v1/knowledge",
            json={"workspace_id": ws_id, "title": "Remove", "content": "B"},
            headers=auth_headers,
        )
        archived_id = resp2.json()["data"]["knowledge"]["id"]

        client.delete(f"/api/v1/knowledge/{archived_id}?workspace_id={ws_id}", headers=auth_headers)

        resp = client.get(f"/api/v1/knowledge?workspace_id={ws_id}", headers=auth_headers)
        items = resp.json()["data"]["items"]
        assert len(items) == 1
        assert items[0]["id"] == entry_id


class TestGetKnowledge:
    def test_get_single_entry(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])

        created = client.post(
            "/api/v1/knowledge",
            json={"workspace_id": ws_id, "title": "Target", "content": "Body"},
            headers=auth_headers,
        )
        entry_id = created.json()["data"]["knowledge"]["id"]

        resp = client.get(
            f"/api/v1/knowledge/{entry_id}?workspace_id={ws_id}",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["knowledge"]["title"] == "Target"

    def test_get_404_missing(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.get(
            f"/api/v1/knowledge/{uuid.uuid4()}?workspace_id={ws_id}",
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_get_cross_tenant_blocked(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        created = client.post(
            "/api/v1/knowledge",
            json={"workspace_id": ws_id, "title": "X", "content": "Y"},
            headers=auth_headers,
        )
        entry_id = created.json()["data"]["knowledge"]["id"]

        resp = client.get(
            f"/api/v1/knowledge/{entry_id}?workspace_id={uuid.uuid4()}",
            headers=auth_headers,
        )
        assert resp.status_code == 404


class TestUpdateKnowledge:
    def test_update_title(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        created = client.post(
            "/api/v1/knowledge",
            json={"workspace_id": ws_id, "title": "Old", "content": "Body"},
            headers=auth_headers,
        )
        entry_id = created.json()["data"]["knowledge"]["id"]

        resp = client.patch(
            f"/api/v1/knowledge/{entry_id}?workspace_id={ws_id}",
            json={"title": "New Title"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["knowledge"]["title"] == "New Title"

    def test_update_type(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        created = client.post(
            "/api/v1/knowledge",
            json={"workspace_id": ws_id, "title": "X", "content": "Y", "knowledge_type": "general"},
            headers=auth_headers,
        )
        entry_id = created.json()["data"]["knowledge"]["id"]

        resp = client.patch(
            f"/api/v1/knowledge/{entry_id}?workspace_id={ws_id}",
            json={"knowledge_type": "pricing"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["knowledge"]["knowledge_type"] == "pricing"

    def test_update_404(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.patch(
            f"/api/v1/knowledge/{uuid.uuid4()}?workspace_id={ws_id}",
            json={"title": "X"},
            headers=auth_headers,
        )
        assert resp.status_code == 404


class TestDeleteKnowledge:
    def test_archive_entry(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        created = client.post(
            "/api/v1/knowledge",
            json={"workspace_id": ws_id, "title": "To Archive", "content": "Body"},
            headers=auth_headers,
        )
        entry_id = created.json()["data"]["knowledge"]["id"]

        resp = client.delete(
            f"/api/v1/knowledge/{entry_id}?workspace_id={ws_id}",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["knowledge"]["status"] == "archived"

    def test_archive_404(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.delete(
            f"/api/v1/knowledge/{uuid.uuid4()}?workspace_id={ws_id}",
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_archive_requires_auth(self, client):
        resp = client.delete(f"/api/v1/knowledge/{uuid.uuid4()}?workspace_id={uuid.uuid4()}")
        assert resp.status_code == 401


class TestGetRelevant:
    def test_relevant_keyword_match(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])

        client.post(
            "/api/v1/knowledge",
            json={"workspace_id": ws_id, "title": "Store Hours", "content": "Mon-Fri 9-5"},
            headers=auth_headers,
        )
        client.post(
            "/api/v1/knowledge",
            json={"workspace_id": ws_id, "title": "Pricing", "content": "$29/mo"},
            headers=auth_headers,
        )

        resp = client.get(
            f"/api/v1/knowledge/relevant?workspace_id={ws_id}&q=hours",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        items = resp.json()["data"]["items"]
        assert len(items) == 1
        assert items[0]["title"] == "Store Hours"

    def test_relevant_requires_auth(self, client):
        resp = client.get(f"/api/v1/knowledge/relevant?workspace_id={uuid.uuid4()}&q=test")
        assert resp.status_code == 401
