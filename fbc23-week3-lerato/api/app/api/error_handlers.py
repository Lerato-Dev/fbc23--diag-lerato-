"""Turns every error into a JSON response (Week 2's errorHandler middleware).

FastAPI calls these handlers when an exception escapes a route or dependency:
  * AppError subclasses   -> the matching 4xx/503 with the error's own message
  * validation failures   -> 400 with one message per invalid field
  * unknown URL / method  -> 404 / 405 in the same JSON shape
  * anything else         -> 500 with a safe message; the full traceback is logged only
"""

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.errors import (
    AppError,
    AuthenticationError,
    BadRequestError,
    ConflictError,
    DatabaseUnavailableError,
    NotFoundError,
)

logger = logging.getLogger("app.errors")

# Checked in order; the first matching class wins.
STATUS_BY_ERROR: list[tuple[type[AppError], int]] = [
    (BadRequestError, status.HTTP_400_BAD_REQUEST),
    (AuthenticationError, status.HTTP_401_UNAUTHORIZED),
    (NotFoundError, status.HTTP_404_NOT_FOUND),
    (ConflictError, status.HTTP_409_CONFLICT),
    (DatabaseUnavailableError, status.HTTP_503_SERVICE_UNAVAILABLE),
]


def error_body(message: str, errors: dict[str, str] | None = None) -> dict:
    body: dict = {"success": False, "message": message}
    if errors:
        body["errors"] = errors
    return body


async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
    status_code = next(
        (code for cls, code in STATUS_BY_ERROR if isinstance(exc, cls)),
        status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
    headers = {"WWW-Authenticate": "Bearer"} if status_code == 401 else None
    return JSONResponse(status_code=status_code, content=error_body(exc.message), headers=headers)


async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
    """FastAPI's default is 422; the specification asks for 400 with a message per field."""
    fields: dict[str, str] = {}
    for err in exc.errors():
        if err.get("type") == "json_invalid":
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content=error_body("Request body is not valid JSON."),
            )
        # loc looks like ("body", "title") or ("query", "status") or ("path", "task_id").
        location = err.get("loc", ())
        field = ".".join(str(part) for part in location[1:]) or str(location[0] if location else "request")
        message = str(err.get("msg", "Invalid value.")).removeprefix("Value error, ")
        fields.setdefault(field, message)

    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content=error_body("Request validation failed.", fields),
    )


async def handle_http_exception(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
    message = "Endpoint not found." if exc.status_code == 404 else str(exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content=error_body(message),
        headers=getattr(exc, "headers", None),
    )


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    # Full detail (exception + traceback) goes to the server log only.
    logger.exception("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_body("An unexpected error occurred. Please try again later."),
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, handle_app_error)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, handle_validation_error)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, handle_http_exception)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, handle_unexpected_error)
