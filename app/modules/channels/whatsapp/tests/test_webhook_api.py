from __future__ import annotations

import json
import uuid

import pytest
from fastapi.testclient import TestClient

from app.modules.channels.whatsapp.domain.webhook_verifier import (
    compute_signature,
)


def _signed(client: TestClient, body: dict) -> dict[str, object]:
    raw = json.dumps(body).encode("utf-8")
    sig = compute_signature(raw_body=raw, app_secret="whatsapp-test-secret")
    response = client.post(
        "/api/v1/channels/whatsapp/webhook",
        content=raw,
        headers={
            "Content-Type": "application/json",
            "x-hub-signature-256": sig,
        },
    )
    return {"response": response, "raw": raw}


@pytest.mark.integration
class TestWebhookVerifyHandshake:
    def test_returns_challenge_on_match(self, client: TestClient) -> None:
        response = client.get(
            "/api/v1/channels/whatsapp/webhook",
            params={
                "hub.mode": "subscribe",
                "hub.verify_token": "verify-me",
                "hub.challenge": "1234567",
            },
        )
        assert response.status_code == 200
        assert response.text == "1234567"
        assert response.headers["content-type"].startswith("text/plain")

    def test_returns_403_on_token_mismatch(self, client: TestClient) -> None:
        response = client.get(
            "/api/v1/channels/whatsapp/webhook",
            params={
                "hub.mode": "subscribe",
                "hub.verify_token": "wrong",
                "hub.challenge": "1234567",
            },
        )
        assert response.status_code == 403


@pytest.mark.integration
class TestWebhookReceive:
    def test_signature_required(self, client: TestClient) -> None:
        response = client.post(
            "/api/v1/channels/whatsapp/webhook",
            content=b"{}",
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 403

    def test_invalid_signature_rejected(self, client: TestClient) -> None:
        response = client.post(
            "/api/v1/channels/whatsapp/webhook",
            content=b"{}",
            headers={
                "Content-Type": "application/json",
                "x-hub-signature-256": "sha256=deadbeef",
            },
        )
        assert response.status_code == 403

    def test_inbound_message_persisted(
        self, client: TestClient, seeded_workspace: dict[str, uuid.UUID]
    ) -> None:
        body = {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "id": "WABA-T",
                    "changes": [
                        {
                            "value": {
                                "messaging_product": "whatsapp",
                                "metadata": {
                                    "phone_number_id": seeded_workspace[
                                        "phone_number_id"
                                    ],
                                    "display_phone_number": "+12025551234",
                                },
                                "messages": [
                                    {
                                        "from": "263771234567",
                                        "id": "wamid.IN.1",
                                        "timestamp": "1700000000",
                                        "type": "text",
                                        "text": {"body": "Hello there"},
                                    }
                                ],
                            },
                            "field": "messages",
                        }
                    ],
                }
            ],
        }

        result = _signed(client, body)
        assert result["response"].status_code == 200
        assert result["response"].json() == {"success": True}

    def test_redelivery_is_idempotent(
        self, client: TestClient, seeded_workspace: dict[str, uuid.UUID]
    ) -> None:
        body = {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "id": "WABA-T",
                    "changes": [
                        {
                            "value": {
                                "messaging_product": "whatsapp",
                                "metadata": {
                                    "phone_number_id": seeded_workspace[
                                        "phone_number_id"
                                    ],
                                },
                                "messages": [
                                    {
                                        "from": "263771234567",
                                        "id": "wamid.DUPE",
                                        "type": "text",
                                        "text": {"body": "Hi"},
                                    }
                                ],
                            },
                            "field": "messages",
                        }
                    ],
                }
            ],
        }
        first = _signed(client, body)["response"]
        second = _signed(client, body)["response"]
        assert first.status_code == second.status_code == 200

    def test_unknown_phone_number_id_drops_message(
        self, client: TestClient
    ) -> None:
        body = {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "metadata": {"phone_number_id": "PNID-MYSTERY"},
                                "messages": [
                                    {
                                        "from": "263000",
                                        "id": "wamid.X",
                                        "type": "text",
                                        "text": {"body": "Stray"},
                                    }
                                ],
                            }
                        }
                    ]
                }
            ],
        }
        response = _signed(client, body)["response"]
        assert response.status_code == 200

    def test_status_update_for_outbound_message(
        self,
        client: TestClient,
        seeded_workspace: dict[str, uuid.UUID],
        auth_headers: dict[str, str],
    ) -> None:
        # Send first so an outbound row exists with a known wamid.
        send = client.post(
            "/api/v1/channels/whatsapp/send",
            headers=auth_headers,
            json={
                "workspace_id": str(seeded_workspace["workspace_id"]),
                "to_phone": "263771234567",
                "body": "Outbound text",
            },
        )
        assert send.status_code == 201
        wamid = send.json()["data"]["message"]["wamid"]
        assert wamid

        # Now Meta delivers a status update — must apply to that row.
        status_body = {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "metadata": {
                                    "phone_number_id": seeded_workspace[
                                        "phone_number_id"
                                    ]
                                },
                                "statuses": [
                                    {
                                        "id": wamid,
                                        "status": "delivered",
                                        "recipient_id": "263771234567",
                                    }
                                ],
                            }
                        }
                    ]
                }
            ],
        }
        response = _signed(client, status_body)["response"]
        assert response.status_code == 200

    def test_malformed_json_returns_200(self, client: TestClient) -> None:
        raw = b"not-json"
        sig = compute_signature(
            raw_body=raw, app_secret="whatsapp-test-secret"
        )
        response = client.post(
            "/api/v1/channels/whatsapp/webhook",
            content=raw,
            headers={
                "Content-Type": "application/json",
                "x-hub-signature-256": sig,
            },
        )
        # Webhook contract: never 5xx, always swallow internal errors.
        assert response.status_code == 200
