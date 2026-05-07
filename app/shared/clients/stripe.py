from __future__ import annotations

import logging
from typing import Any

try:
    import stripe as stripe_lib
    _HAS_STRIPE = True
except ImportError:
    stripe_lib = None  # type: ignore[assignment]
    _HAS_STRIPE = False

from app.shared.kernel.config import settings

_logger = logging.getLogger(__name__)


def _get_client() -> Any | None:
    if not _HAS_STRIPE:
        _logger.warning("Stripe package not installed; Stripe calls will be skipped")
        return None
    if not settings.stripe_secret_key:
        _logger.warning("Stripe secret key not configured; Stripe calls will be skipped")
        return None
    return stripe_lib.Stripe(
        settings.stripe_secret_key,
        http_client=stripe_lib.HTTPXClient(timeout=10.0),
        max_network_retries=2,
    )


def verify_webhook_signature(payload: bytes, signature: str) -> bool:
    """Verify a Stripe webhook signature. Returns True if valid.

    Fails closed — returns False whenever the secret is absent or the
    Stripe library is not installed so no unauthenticated event is processed.
    """
    if not settings.stripe_webhook_secret:
        _logger.error("Stripe webhook secret not configured; rejecting event")
        return False
    if not _HAS_STRIPE:
        _logger.error("Stripe package not installed; rejecting webhook event")
        return False
    try:
        stripe_lib.Webhook.construct_event(
            payload=payload,
            sig_header=signature,
            secret=settings.stripe_webhook_secret,
        )
        return True
    except (stripe_lib.error.SignatureVerificationError, ValueError) as exc:
        _logger.warning("Stripe webhook signature verification failed: %s", exc)
        return False


def parse_webhook_event(payload: bytes, signature: str) -> dict[str, Any] | None:
    """Parse a Stripe webhook event. Returns the event dict or None."""
    if not settings.stripe_webhook_secret:
        _logger.warning("Stripe webhook secret not configured")
        return None
    if not _HAS_STRIPE:
        return None
    try:
        event = stripe_lib.Webhook.construct_event(
            payload=payload,
            sig_header=signature,
            secret=settings.stripe_webhook_secret,
        )
        return event  # type: ignore[return-value]
    except Exception as exc:
        _logger.warning("Failed to parse Stripe webhook: %s", exc)
        return None


async def create_checkout_session(
    *,
    customer_email: str,
    price_id: str,
    success_url: str,
    cancel_url: str,
    tenant_id: str,
) -> dict[str, Any] | None:
    """Create a Stripe Checkout session. Returns the session dict or None."""
    client = _get_client()
    if client is None:
        return None

    try:
        session = await client.checkout.sessions.create_async(
            mode="subscription",
            customer_email=customer_email,
            line_items=[{"price": price_id, "quantity": 1}],
            success_url=success_url,
            cancel_url=cancel_url,
            metadata={"tenant_id": tenant_id},
        )
        return {"url": session.url, "id": session.id}
    except Exception as exc:
        _logger.exception("Failed to create Stripe checkout session")
        raise


async def cancel_subscription(subscription_id: str) -> bool:
    """Cancel a Stripe subscription. Returns True on success."""
    client = _get_client()
    if client is None:
        return False
    try:
        await client.subscriptions.cancel_async(subscription_id)
        return True
    except Exception:
        _logger.exception("Failed to cancel Stripe subscription %s", subscription_id)
        return False
