from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.shared.kernel.config import settings

_SECURITY_HEADERS: dict[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "X-XSS-Protection": "1; mode=block",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline'"
    ),
}

_HSTS_HEADER = "max-age=31536000; includeSubDomains; preload"

# Swagger UI and ReDoc load scripts + styles from cdn.jsdelivr.net.
# The strict CSP above would block them, causing a blank white page.
# Docs URLs are disabled in production by create_app() in app_factory.py.
_DOCS_PATHS = frozenset({"/docs", "/redoc", "/openapi.json"})


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add standard security headers to every response.

    HSTS (Strict-Transport-Security) is only set in production since it
    requires HTTPS and would break local development.
    """

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        response = await call_next(request)

        if request.url.path in _DOCS_PATHS:
            # Docs UI is dev-only; apply non-CSP headers only so Swagger/ReDoc
            # can load their CDN assets without being blocked.
            headers = {k: v for k, v in _SECURITY_HEADERS.items() if k != "Content-Security-Policy"}
        else:
            headers = _SECURITY_HEADERS

        response.headers.update(headers)
        if settings.is_production:
            response.headers["Strict-Transport-Security"] = _HSTS_HEADER
        return response
