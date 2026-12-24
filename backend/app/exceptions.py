"""Client-facing errors. Response bodies stay free of traces and secrets."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.logging_config import redact

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Expected failure with a stable code and an HTTP status."""

    def __init__(
        self,
        *,
        code: str,
        message: str,
        status_code: int,
        detail: dict | list | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.detail = detail


def error_payload(
    *,
    code: str,
    message: str,
    detail: dict | list | None = None,
) -> dict[str, object]:
    return {
        "code": code,
        "message": redact(message),
        "detail": detail,
    }


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        logger.warning("Application error code=%s status=%s", exc.code, exc.status_code)
        return JSONResponse(
            status_code=exc.status_code,
            headers={"Retry-After": str(exc.detail["retry_after"])} if exc.status_code == 429 and isinstance(exc.detail, dict) and "retry_after" in exc.detail else {},
            content=error_payload(code=exc.code, message=exc.message, detail=exc.detail),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {
                "type": item.get("type"),
                "loc": list(item.get("loc", [])),
                "msg": redact(str(item.get("msg", ""))),
            }
            for item in exc.errors()
        ]
        logger.info("Request validation failed error_count=%s", len(errors))
        return JSONResponse(
            status_code=422,
            content=error_payload(
                code="validation_error",
                message="Request validation failed.",
                detail={"errors": errors},
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        if isinstance(exc.detail, str):
            message = exc.detail
            detail = None
        else:
            message = "Request failed."
            detail = exc.detail if isinstance(exc.detail, dict) else None
        return JSONResponse(
            status_code=exc.status_code,
            content=error_payload(code="http_error", message=message, detail=detail),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server error type=%s", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content=error_payload(
                code="internal_error",
                message="An unexpected error occurred.",
                detail=None,
            ),
        )
