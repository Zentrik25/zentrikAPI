from __future__ import annotations

from fastapi import FastAPI

from app.bootstrap.exception_handlers import register_exception_handlers
from app.bootstrap.lifespan import lifespan
from app.bootstrap.middleware import register_middleware
from app.bootstrap.routing import register_routes
from app.shared.kernel.config import settings


def create_app() -> FastAPI:
    """Build and return the configured FastAPI application instance.

    This is the single composition root for the entire application.
    Every module is wired here — middleware, exception handlers, and
    route registration.
    """
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        debug=settings.debug,
        lifespan=lifespan,
        docs_url="/docs" if settings.debug else None,
        redoc_url="/redoc" if settings.debug else None,
    )

    register_middleware(app)
    register_exception_handlers(app)
    register_routes(app)

    return app
