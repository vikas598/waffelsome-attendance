"""Every error leaves the API as {"code": "...", "message": "..."}, plus extra fields."""

from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException


class AppError(Exception):
    def __init__(self, code: str, message: str, status_code: int, **extra: Any) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.extra = extra


def error_response(
    status_code: int,
    code: str,
    message: str,
    headers: dict[str, str] | None = None,
    **extra: Any,
) -> JSONResponse:
    return JSONResponse(
        {**extra, "code": code, "message": message}, status_code=status_code, headers=headers
    )


async def _handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    return error_response(exc.status_code, exc.code, exc.message, **exc.extra)


async def _handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    # Report where and why, never the submitted value: it may be a password or a location.
    fields = [
        {
            "field": ".".join(str(part) for part in error["loc"]),
            "message": error["msg"].removeprefix("Value error, "),
        }
        for error in exc.errors()
    ]
    return error_response(422, "VALIDATION_ERROR", "Some fields are missing or invalid.", fields=fields)


async def _handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
    too_large = exc.status_code == HTTPStatus.REQUEST_ENTITY_TOO_LARGE
    code = "BODY_TOO_LARGE" if too_large else HTTPStatus(exc.status_code).name
    return error_response(exc.status_code, code, str(exc.detail), headers=exc.headers)


async def _handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    # The server still logs the traceback; the caller learns nothing about internals.
    return error_response(500, "INTERNAL_SERVER_ERROR", "Something went wrong.")


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _handle_app_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(HTTPException, _handle_http_error)
    app.add_exception_handler(Exception, _handle_unexpected_error)
