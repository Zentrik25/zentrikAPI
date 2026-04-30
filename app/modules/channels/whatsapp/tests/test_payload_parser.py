from __future__ import annotations

import pytest

from app.modules.channels.whatsapp.domain.entities import (
    MessageStatus,
    MessageType,
)
from app.modules.channels.whatsapp.domain.payload_parser import (
    parse_inbound_payload,
)


def _envelope(*, messages=None, statuses=None, phone_number_id="PNID-1"):
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "WABA-1",
                "changes": [
                    {
                        "value": {
                            "messaging_product": "whatsapp",
                            "metadata": {
                                "phone_number_id": phone_number_id,
                                "display_phone_number": "+12025551234",
                            },
                            "messages": messages or [],
                            "statuses": statuses or [],
                        },
                        "field": "messages",
                    }
                ],
            }
        ],
    }


@pytest.mark.unit
class TestInboundMessages:
    def test_parses_text_message(self) -> None:
        payload = _envelope(
            messages=[
                {
                    "from": "263771234567",
                    "id": "wamid.AAA",
                    "timestamp": "1700000000",
                    "type": "text",
                    "text": {"body": "Hello"},
                }
            ]
        )

        parsed = parse_inbound_payload(payload)

        assert len(parsed.messages) == 1
        msg = parsed.messages[0]
        assert msg.wamid == "wamid.AAA"
        assert msg.from_phone == "263771234567"
        assert msg.phone_number_id == "PNID-1"
        assert msg.message_type is MessageType.TEXT
        assert msg.text_body == "Hello"
        assert msg.timestamp == "1700000000"
        assert parsed.parse_errors == []

    def test_unknown_type_is_classified_unknown(self) -> None:
        payload = _envelope(
            messages=[
                {
                    "from": "263771234567",
                    "id": "wamid.UNK",
                    "type": "sticker",
                }
            ]
        )

        parsed = parse_inbound_payload(payload)
        assert parsed.messages[0].message_type is MessageType.UNKNOWN
        assert parsed.messages[0].text_body is None

    def test_missing_required_fields_recorded_as_error(self) -> None:
        payload = _envelope(
            messages=[{"type": "text", "text": {"body": "no id"}}]
        )

        parsed = parse_inbound_payload(payload)

        assert parsed.messages == []
        assert any("missing id" in e for e in parsed.parse_errors)

    def test_handles_completely_malformed_payload(self) -> None:
        for junk in [None, [], "string", 42, {"entry": "not a list"}]:
            parsed = parse_inbound_payload(junk)  # type: ignore[arg-type]
            assert parsed.messages == []
            assert parsed.statuses == []


@pytest.mark.unit
class TestStatusUpdates:
    def test_parses_known_status(self) -> None:
        payload = _envelope(
            statuses=[
                {
                    "id": "wamid.OUT",
                    "status": "delivered",
                    "recipient_id": "263771234567",
                    "timestamp": "1700000099",
                }
            ]
        )

        parsed = parse_inbound_payload(payload)

        assert len(parsed.statuses) == 1
        s = parsed.statuses[0]
        assert s.wamid == "wamid.OUT"
        assert s.status is MessageStatus.DELIVERED
        assert s.recipient_phone == "263771234567"
        assert s.error_code is None

    def test_failed_status_carries_error(self) -> None:
        payload = _envelope(
            statuses=[
                {
                    "id": "wamid.OUT",
                    "status": "failed",
                    "errors": [
                        {"code": 131000, "title": "Generic user error"}
                    ],
                }
            ]
        )

        parsed = parse_inbound_payload(payload)

        s = parsed.statuses[0]
        assert s.status is MessageStatus.FAILED
        assert s.error_code == "131000"
        assert s.error_message == "Generic user error"

    def test_unknown_status_value_is_logged_as_error(self) -> None:
        payload = _envelope(
            statuses=[{"id": "wamid.X", "status": "exploded"}]
        )

        parsed = parse_inbound_payload(payload)

        assert parsed.statuses == []
        assert any("unknown status" in e for e in parsed.parse_errors)
