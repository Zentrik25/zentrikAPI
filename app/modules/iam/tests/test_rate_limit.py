"""Tests for the get_client_ip utility."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.shared.api.rate_limit import get_client_ip


class TestGetClientIP:
    def test_x_forwarded_for_takes_priority(self) -> None:
        request = MagicMock()
        request.headers = {"X-Forwarded-For": " 1.2.3.4, 10.0.0.1 "}
        request.client.host = "10.0.0.99"
        assert get_client_ip(request) == "1.2.3.4"

    def test_falls_back_to_client_host(self) -> None:
        request = MagicMock()
        request.headers = {}
        request.client.host = "192.168.1.1"
        assert get_client_ip(request) == "192.168.1.1"

    def test_returns_unknown_when_no_client(self) -> None:
        request = MagicMock()
        request.headers = {}
        request.client = None
        assert get_client_ip(request) == "unknown"
