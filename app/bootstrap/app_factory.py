from fastapi import FastAPI
from fastapi.responses import ORJSONResponse

from app.bootstrap.exception_handlers import register_exception_handlers
from app.bootstrap.lifespan import lifespan
from app.bootstrap.middleware import register_middleware
from app.bootstrap.routing import register_routes
from app.shared.kernel.config import settings


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        debug=settings.debug,
        default_response_class=ORJSONResponse,
        lifespan=lifespan,
    )

    register_middleware(app)
    register_exception_handlers(app)
    register_routes(app)

    return app