from __future__ import annotations

import pytest

from app.modules.channels.whatsapp.domain.webhook_verifier import (
    compute_signature,
    verify_signature,
    verify_subscribe_challenge,
)


@pytest.mark.unit
class TestSubscribeChallenge:
    def test_returns_challenge_on_match(self) -> None:
        out = verify_subscribe_challenge(
            mode="subscribe",
            token="t0ken",
            challenge="abc123",
            expected_token="t0ken",
        )
        assert out == "abc123"

    def test_token_mismatch_returns_none(self) -> None:
        assert (
            verify_subscribe_challenge(
                mode="subscribe",
                token="wrong",
                challenge="abc",
                expected_token="t0ken",
            )
            is None
        )

    def test_wrong_mode_returns_none(self) -> None:
        assert (
            verify_subscribe_challenge(
                mode="unsubscribe",
                token="t0ken",
                challenge="abc",
                expected_token="t0ken",
            )
            is None
        )

    @pytest.mark.parametrize(
        "missing",
        ["token", "challenge", "expected_token"],
    )
    def test_missing_input_returns_none(self, missing: str) -> None:
        kwargs = {
            "mode": "subscribe",
            "token": "t0ken",
            "challenge": "abc",
            "expected_token": "t0ken",
        }
        kwargs[missing] = None  # type: ignore[assignment]
        assert verify_subscribe_challenge(**kwargs) is None  # type: ignore[arg-type]


@pytest.mark.unit
class TestSignatureVerification:
    def test_valid_signature_passes(self) -> None:
        body = b'{"hello":"world"}'
        sig = compute_signature(raw_body=body, app_secret="secret")
        assert verify_signature(
            raw_body=body, signature_header=sig, app_secret="secret"
        ) is True

    def test_tampered_body_fails(self) -> None:
        body = b'{"hello":"world"}'
        sig = compute_signature(raw_body=body, app_secret="secret")
        assert (
            verify_signature(
                raw_body=b'{"hello":"WORLD"}',
                signature_header=sig,
                app_secret="secret",
            )
            is False
        )

    def test_wrong_secret_fails(self) -> None:
        body = b'{}'
        sig = compute_signature(raw_body=body, app_secret="alpha")
        assert (
            verify_signature(
                raw_body=body, signature_header=sig, app_secret="bravo"
            )
            is False
        )

    def test_missing_prefix_fails(self) -> None:
        assert (
            verify_signature(
                raw_body=b'{}',
                signature_header="deadbeef",
                app_secret="s",
            )
            is False
        )

    def test_no_secret_configured_fails_closed(self) -> None:
        assert (
            verify_signature(
                raw_body=b'{}',
                signature_header="sha256=abc",
                app_secret=None,
            )
            is False
        )
