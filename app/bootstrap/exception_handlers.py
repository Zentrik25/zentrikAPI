from __future__ import annotations

import asyncio

from fastapi import FastAPI, Request, status
from fastapi.responses import ORJSONResponse
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.shared.kernel.exceptions import AppException
from app.shared.kernel.logging import get_logger

logger = get_logger(__name__)


def register_exception_handlers(app: FastAPI) -> None:

    @app.exception_handler(AppException)
    async def handle_app_exception(_: Request, exc: AppException) -> ORJSONResponse:
        return ORJSONResponse(
            status_code=exc.status_code,
            content={
                "success": False,
                "message": exc.message,
                "error_code": exc.error_code,
            },
        )

    @app.exception_handler(ValidationError)
    async def handle_validation_error(
        _: Request, exc: ValidationError
    ) -> ORJSONResponse:
        return ORJSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "success": False,
                "message": "Request validation failed",
                "error_code": "validation_error",
                "details": [
                    {"field": ".".join(str(loc) for loc in e["loc"]), "message": e["msg"]}
                    for e in exc.errors()
                ],
            },
        )

    @app.exception_handler(SQLAlchemyError)
    async def handle_database_error(
        _: Request, __: SQLAlchemyError
    ) -> ORJSONResponse:
        return ORJSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "success": False,
                "message": "An internal error occurred",
                "error_code": "database_error",
            },
        )

    @app.exception_handler(Exception)
    async def handle_unhandled(_: Request, exc: Exception) -> ORJSONResponse:
        if isinstance(exc, asyncio.CancelledError):
            return ORJSONResponse(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
        logger.exception("unhandled_exception")
        return ORJSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "success": False,
                "message": "An unexpected error occurred",
                "error_code": "internal_error",
            },
        )
