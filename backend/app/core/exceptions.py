"""Domain exceptions and centralized FastAPI error handlers."""

from typing import Any
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError


class AppError(Exception):
    """Base application error carrying a clean HTTP status, error code, and user message."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "BAD_REQUEST",
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Authentication required.", details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            code="UNAUTHORIZED",
            status_code=status.HTTP_401_UNAUTHORIZED,
            details=details,
        )


class ForbiddenError(AppError):
    def __init__(self, message: str = "You do not have permission to perform this action.", details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            code="FORBIDDEN",
            status_code=status.HTTP_403_FORBIDDEN,
            details=details,
        )


class NotFoundError(AppError):
    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            code="NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
            details=details,
        )


class InsufficientFundsError(AppError):
    def __init__(
        self,
        message: str,
        *,
        available: str | None = None,
        required: str | None = None,
    ) -> None:
        details = {}
        if available is not None:
            details["available_balance"] = available
        if required is not None:
            details["required_amount"] = required
        super().__init__(
            message,
            code="INSUFFICIENT_FUNDS",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=details,
        )


class InsufficientStockError(AppError):
    def __init__(
        self,
        message: str,
        *,
        product_name: str | None = None,
        available: int | None = None,
        requested: int | None = None,
    ) -> None:
        details: dict[str, Any] = {}
        if product_name is not None:
            details["product_name"] = product_name
        if available is not None:
            details["available_quantity"] = available
        if requested is not None:
            details["requested_quantity"] = requested
        super().__init__(
            message,
            code="INSUFFICIENT_STOCK",
            status_code=status.HTTP_409_CONFLICT,
            details=details,
        )


class BusinessRuleError(AppError):
    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            code="BUSINESS_RULE_VIOLATION",
            status_code=status.HTTP_409_CONFLICT,
            details=details,
        )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach centralized JSON exception handlers so internals never leak to clients."""

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        clean_errors = []
        for err in exc.errors():
            loc = ".".join(str(part) for part in err.get("loc", []) if part != "body")
            clean_errors.append(
                {
                    "field": loc or "request",
                    "message": err.get("msg", "Invalid value"),
                }
            )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Some input values are invalid. Please check the form and try again.",
                    "details": {"fields": clean_errors},
                }
            },
        )

    @app.exception_handler(IntegrityError)
    async def handle_integrity_error(
        _request: Request, _exc: IntegrityError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "error": {
                    "code": "DATA_CONFLICT",
                    "message": "This action conflicts with an existing record or database rule.",
                    "details": {},
                }
            },
        )

    @app.exception_handler(SQLAlchemyError)
    async def handle_db_error(
        _request: Request, _exc: SQLAlchemyError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": {
                    "code": "DATABASE_ERROR",
                    "message": "A database error occurred while saving your request. Please try again.",
                    "details": {},
                }
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(
        _request: Request, _exc: Exception
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected server error occurred. Please try again later.",
                    "details": {},
                }
            },
        )
