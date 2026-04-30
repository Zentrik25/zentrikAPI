from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient


@pytest.mark.integration
class TestCreateWorkspace:
    def test_creates_workspace_for_authenticated_user(
        self, client: TestClient, auth_headers: dict[str, str], seed_user: uuid.UUID
    ) -> None:
        response = client.post(
            "/api/v1/workspaces",
            json={"name": "Acme Inc.", "slug": "acme"},
            headers=auth_headers,
        )

        assert response.status_code == 201
        body = response.json()
        assert body["success"] is True
        ws = body["data"]["workspace"]
        assert ws["name"] == "Acme Inc."
        assert ws["slug"] == "acme"
        assert ws["status"] == "active"
        assert ws["owner_user_id"] == str(seed_user)

    def test_auto_derives_slug_from_name(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        response = client.post(
            "/api/v1/workspaces",
            json={"name": "My Cool Org!!"},
            headers=auth_headers,
        )

        assert response.status_code == 201
        assert response.json()["data"]["workspace"]["slug"] == "my-cool-org"

    def test_rejects_duplicate_slug(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        client.post(
            "/api/v1/workspaces",
            json={"name": "Acme", "slug": "acme"},
            headers=auth_headers,
        )
        response = client.post(
            "/api/v1/workspaces",
            json={"name": "Acme Two", "slug": "acme"},
            headers=auth_headers,
        )

        assert response.status_code == 409
        assert response.json()["error_code"] == "conflict"

    def test_rejects_unauthenticated(self, client: TestClient) -> None:
        response = client.post(
            "/api/v1/workspaces",
            json={"name": "Acme"},
        )
        assert response.status_code == 401


@pytest.mark.integration
class TestListMyWorkspaces:
    def test_returns_only_my_workspaces(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        other_auth_headers: dict[str, str],
    ) -> None:
        client.post(
            "/api/v1/workspaces",
            json={"name": "Mine One", "slug": "mine-one"},
            headers=auth_headers,
        )
        client.post(
            "/api/v1/workspaces",
            json={"name": "Mine Two", "slug": "mine-two"},
            headers=auth_headers,
        )
        client.post(
            "/api/v1/workspaces",
            json={"name": "Theirs", "slug": "theirs"},
            headers=other_auth_headers,
        )

        response = client.get("/api/v1/workspaces/me", headers=auth_headers)

        assert response.status_code == 200
        slugs = {w["slug"] for w in response.json()["data"]["workspaces"]}
        assert slugs == {"mine-one", "mine-two"}

    def test_returns_empty_when_no_workspaces(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        response = client.get("/api/v1/workspaces/me", headers=auth_headers)
        assert response.status_code == 200
        assert response.json()["data"]["workspaces"] == []


@pytest.mark.integration
class TestUpdateWorkspace:
    def _create(
        self, client: TestClient, headers: dict[str, str], slug: str = "acme"
    ) -> dict:
        response = client.post(
            "/api/v1/workspaces",
            json={"name": "Acme", "slug": slug},
            headers=headers,
        )
        assert response.status_code == 201
        return response.json()["data"]["workspace"]

    def test_owner_can_rename(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        ws = self._create(client, auth_headers)
        response = client.patch(
            f"/api/v1/workspaces/{ws['id']}",
            json={"name": "Renamed Co"},
            headers=auth_headers,
        )

        assert response.status_code == 200
        assert response.json()["data"]["workspace"]["name"] == "Renamed Co"

    def test_owner_can_change_slug(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        ws = self._create(client, auth_headers)
        response = client.patch(
            f"/api/v1/workspaces/{ws['id']}",
            json={"slug": "new-slug"},
            headers=auth_headers,
        )

        assert response.status_code == 200
        assert response.json()["data"]["workspace"]["slug"] == "new-slug"

    def test_owner_can_suspend_and_reactivate(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        ws = self._create(client, auth_headers)

        suspend = client.patch(
            f"/api/v1/workspaces/{ws['id']}",
            json={"status": "suspended"},
            headers=auth_headers,
        )
        assert suspend.status_code == 200
        assert suspend.json()["data"]["workspace"]["status"] == "suspended"

        reactivate = client.patch(
            f"/api/v1/workspaces/{ws['id']}",
            json={"status": "active"},
            headers=auth_headers,
        )
        assert reactivate.status_code == 200
        assert reactivate.json()["data"]["workspace"]["status"] == "active"

    def test_archived_is_terminal(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        ws = self._create(client, auth_headers)

        archive = client.patch(
            f"/api/v1/workspaces/{ws['id']}",
            json={"status": "archived"},
            headers=auth_headers,
        )
        assert archive.status_code == 200

        # Archived workspace is immutable
        rename = client.patch(
            f"/api/v1/workspaces/{ws['id']}",
            json={"name": "Should Fail"},
            headers=auth_headers,
        )
        assert rename.status_code == 403

    def test_non_owner_cannot_update(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        other_auth_headers: dict[str, str],
    ) -> None:
        ws = self._create(client, auth_headers)
        response = client.patch(
            f"/api/v1/workspaces/{ws['id']}",
            json={"name": "Hijacked"},
            headers=other_auth_headers,
        )
        assert response.status_code == 403
        assert response.json()["error_code"] == "forbidden"

    def test_unknown_workspace_returns_404(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        response = client.patch(
            f"/api/v1/workspaces/{uuid.uuid4()}",
            json={"name": "Anything"},
            headers=auth_headers,
        )
        assert response.status_code == 404

    def test_invalid_status_transition_rejected(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        ws = self._create(client, auth_headers)
        client.patch(
            f"/api/v1/workspaces/{ws['id']}",
            json={"status": "archived"},
            headers=auth_headers,
        )
        # Body validation passes, but the transition rule fails before
        # ensure_mutable runs because status equality is checked first.
        # Either way, the request must not silently succeed.
        response = client.patch(
            f"/api/v1/workspaces/{ws['id']}",
            json={"status": "active"},
            headers=auth_headers,
        )
        assert response.status_code in (403, 422)

    def test_duplicate_slug_on_update_rejected(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        self._create(client, auth_headers, slug="taken")
        ws = self._create(client, auth_headers, slug="free")
        response = client.patch(
            f"/api/v1/workspaces/{ws['id']}",
            json={"slug": "taken"},
            headers=auth_headers,
        )
        assert response.status_code == 409
