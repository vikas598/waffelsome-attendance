"""Refuses oversized request bodies while they arrive, before anything is parsed or signed in."""

from starlette.datastructures import Headers
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import error_response

# A check-in photo may be 5 MB (services/attendance.py), plus its form fields.
MAX_BODY_BYTES = 6 * 1024 * 1024


class BodyTooLarge(HTTPException):
    """An HTTPException, because FastAPI turns any other error while reading a body into a 400."""

    def __init__(self) -> None:
        super().__init__(413, "That is too large to send.")


class BodyLimit:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        length = Headers(scope=scope).get("content-length", "")
        if length.isdecimal() and int(length) > MAX_BODY_BYTES:
            refused = BodyTooLarge()
            response = error_response(413, "BODY_TOO_LARGE", refused.detail)
            return await response(scope, receive, send)

        received = 0

        async def counted() -> Message:
            # The length is optional and could be a lie.
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > MAX_BODY_BYTES:
                raise BodyTooLarge()
            return message

        await self.app(scope, counted, send)
