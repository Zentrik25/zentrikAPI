from __future__ import annotations

from http import HTTPStatus


class AppException(Exception):
    """Base application exception with HTTP status and machine-readable error code.

    All domain and application-layer exceptions should extend this so the
    global exception handler can produce consistent error responses.
    """

    def __init__(
        self,
        message: str,
        *,
        status_code: int = HTTPStatus.BAD_REQUEST,
        error_code: str = "application_error",
    ) -> None:
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        super().__init__(message)


class NotFoundException(AppException):
    """Resource not found."""

    def __init__(self, message: str = "Resource not found") -> None:
        super().__init__(
            message,
            status_code=HTTPStatus.NOT_FOUND,
            error_code="not_found",
        )


class ConflictException(AppException):
    """Resource already exists or state conflict."""

    def __init__(self, message: str = "Resource already exists") -> None:
        super().__init__(
            message,
            status_code=HTTPStatus.CONFLICT,
            error_code="conflict",
        )


class ForbiddenException(AppException):
    """Authenticated but insufficient permissions."""

    def __init__(self, message: str = "Insufficient permissions") -> None:
        super().__init__(
            message,
            status_code=HTTPStatus.FORBIDDEN,
            error_code="forbidden",
        )


class UnauthorizedException(AppException):
    """Missing or invalid authentication."""

    def __init__(self, message: str = "Authentication required") -> None:
        super().__init__(
            message,
            status_code=HTTPStatus.UNAUTHORIZED,
            error_code="unauthorized",
        )


class ValidationException(AppException):
    """Request validation failure."""

    def __init__(self, message: str = "Validation failed") -> None:
        super().__init__(
            message,
            status_code=HTTPStatus.UNPROCESSABLE_ENTITY,
            error_code="validation_error",
        )


class ServiceUnavailableException(AppException):
    """External service is unavailable."""

    def __init__(self, message: str = "Service temporarily unavailable") -> None:
        super().__init__(
            message,
            status_code=HTTPStatus.SERVICE_UNAVAILABLE,
            error_code="service_unavailable",
        )
