from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.modules.channels.whatsapp.domain.entities import (
    MessageStatus,
    MessageType,
)


@dataclass(frozen=True)
class ParsedInboundMessage:
    wamid: str
    from_phone: str
    phone_number_id: str
    message_type: MessageType
    text_body: str | None
    timestamp: str | None
    raw: dict[str, Any]


@dataclass(frozen=True)
class ParsedStatusUpdate:
    wamid: str
    status: MessageStatus
    recipient_phone: str | None
    timestamp: str | None
    error_code: str | None
    error_message: str | None


@dataclass
class ParsedWebhook:
    messages: list[ParsedInboundMessage] = field(default_factory=list)
    statuses: list[ParsedStatusUpdate] = field(default_factory=list)
    parse_errors: list[str] = field(default_factory=list)


_MESSAGE_TYPE_MAP: dict[str, MessageType] = {
    "text": MessageType.TEXT,
    "image": MessageType.IMAGE,
    "audio": MessageType.AUDIO,
    "video": MessageType.VIDEO,
    "document": MessageType.DOCUMENT,
    "location": MessageType.LOCATION,
    "interactive": MessageType.INTERACTIVE,
}

_STATUS_MAP: dict[str, MessageStatus] = {
    "sent": MessageStatus.SENT,
    "delivered": MessageStatus.DELIVERED,
    "read": MessageStatus.READ,
    "failed": MessageStatus.FAILED,
}


def parse_inbound_payload(payload: dict[str, Any]) -> ParsedWebhook:
    """Best-effort parse of a Meta WhatsApp webhook POST body.

    This function MUST NOT raise on malformed input — Meta retries failed
    webhooks aggressively, so we collect what we can and swallow per-entry
    errors into `parse_errors`. The caller still returns 200.
    """
    result = ParsedWebhook()

    if not isinstance(payload, dict):
        result.parse_errors.append("payload is not a dict")
        return result

    for entry in _safe_list(payload.get("entry")):
        for change in _safe_list(_safe_dict(entry).get("changes")):
            value = _safe_dict(_safe_dict(change).get("value"))
            metadata = _safe_dict(value.get("metadata"))
            phone_number_id = str(metadata.get("phone_number_id") or "")

            for raw_msg in _safe_list(value.get("messages")):
                parsed = _parse_message(raw_msg, phone_number_id)
                if isinstance(parsed, ParsedInboundMessage):
                    result.messages.append(parsed)
                elif parsed is not None:
                    result.parse_errors.append(parsed)

            for raw_status in _safe_list(value.get("statuses")):
                parsed = _parse_status(raw_status)
                if isinstance(parsed, ParsedStatusUpdate):
                    result.statuses.append(parsed)
                elif parsed is not None:
                    result.parse_errors.append(parsed)

    return result


def _parse_message(
    raw: object, phone_number_id: str
) -> ParsedInboundMessage | str | None:
    if not isinstance(raw, dict):
        return "message entry is not a dict"

    wamid = raw.get("id")
    from_phone = raw.get("from")
    if not isinstance(wamid, str) or not isinstance(from_phone, str):
        return "message missing id or from"

    type_str = raw.get("type") if isinstance(raw.get("type"), str) else "unknown"
    message_type = _MESSAGE_TYPE_MAP.get(type_str, MessageType.UNKNOWN)

    text_body: str | None = None
    if message_type is MessageType.TEXT:
        text = raw.get("text")
        if isinstance(text, dict):
            body = text.get("body")
            if isinstance(body, str):
                text_body = body

    timestamp = raw.get("timestamp")
    timestamp_str = timestamp if isinstance(timestamp, str) else None

    return ParsedInboundMessage(
        wamid=wamid,
        from_phone=from_phone,
        phone_number_id=phone_number_id,
        message_type=message_type,
        text_body=text_body,
        timestamp=timestamp_str,
        raw=raw,
    )


def _parse_status(raw: object) -> ParsedStatusUpdate | str | None:
    if not isinstance(raw, dict):
        return "status entry is not a dict"

    wamid = raw.get("id")
    status_str = raw.get("status")
    if not isinstance(wamid, str) or not isinstance(status_str, str):
        return "status missing id or status"

    status = _STATUS_MAP.get(status_str)
    if status is None:
        return f"unknown status value: {status_str!r}"

    recipient = raw.get("recipient_id")
    timestamp = raw.get("timestamp")

    error_code: str | None = None
    error_message: str | None = None
    errors = raw.get("errors")
    if isinstance(errors, list) and errors:
        first = errors[0]
        if isinstance(first, dict):
            code = first.get("code")
            title = first.get("title") or first.get("message")
            error_code = str(code) if code is not None else None
            error_message = str(title) if title is not None else None

    return ParsedStatusUpdate(
        wamid=wamid,
        status=status,
        recipient_phone=recipient if isinstance(recipient, str) else None,
        timestamp=timestamp if isinstance(timestamp, str) else None,
        error_code=error_code,
        error_message=error_message,
    )


def _safe_list(value: object) -> list[Any]:
    return value if isinstance(value, list) else []


def _safe_dict(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}
