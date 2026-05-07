from __future__ import annotations

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware

from app.shared.api.middleware.request_id import RequestIDMiddleware
from app.shared.api.middleware.request_logging import RequestLoggingMiddleware
from app.shared.api.middleware.security_headers import SecurityHeadersMiddleware
from app.shared.kernel.config import settings


def register_middleware(app: FastAPI) -> None:
    """Register global middleware in execution order.

    Middleware runs bottom-up on the way in and top-down on the way out.
    The order here reads as "first to handle the request, last to handle
    the response."
    """

    # 1. Request ID — attach/generate X-Request-ID on every request
    app.add_middleware(RequestIDMiddleware)

    # 2. Request logging — method, path, status, duration
    app.add_middleware(RequestLoggingMiddleware)

    # 3. CORS — cross-origin requests from allowed origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 4. Security headers — X-Frame-Options, CSP, HSTS, etc.
    app.add_middleware(SecurityHeadersMiddleware)
