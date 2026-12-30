"""Inbound HTTP policy shared by all routers, mounts and static pages."""

import re

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

HOST = re.compile(r"(?:localhost|127\.0\.0\.1|\[::1\])(?::([0-9]{1,5}))?")
CSP = (
    "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'; "
    "form-action 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'"
)


def rejection(scope: Scope) -> tuple[int, str] | None:
    headers = Headers(scope=scope)
    host = headers.get("host", "")
    matched = HOST.fullmatch(host)
    if (
        len(headers.getlist("host")) != 1
        or not matched
        or (matched[1] and not 1 <= int(matched[1]) <= 65535)
        or headers.getlist("origin") not in ([], [f"{scope['scheme']}://{host}"])
        or headers.getlist("sec-fetch-site") not in ([], ["same-origin"], ["none"])
    ):
        return 403, "Use the local QueryFlight origin."
    if scope["method"] not in {"GET", "HEAD", "OPTIONS"}:
        if headers.getlist("x-queryflight") != ["1"]:
            return 403, "Local action header required."
        if "transfer-encoding" in headers or headers.get("content-length", "0") != "0":
            media = headers.getlist("content-type")
            if len(media) != 1 or media[0].partition(";")[0].strip().lower() != "application/json":
                return 415, "Use application/json."
    return None


def protect(headers: MutableHeaders, path: str, status: int) -> None:
    headers["X-Frame-Options"] = "DENY"
    headers["X-Content-Type-Options"] = "nosniff"
    headers["Referrer-Policy"] = "no-referrer"
    headers.setdefault("Content-Security-Policy", CSP)
    if path.startswith(("/api/", "/openapi.json")) or status >= 400:
        headers["Cache-Control"] = "no-store"


class LocalPolicy:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def protected(message: Message) -> None:
            if message["type"] == "http.response.start":
                protect(MutableHeaders(scope=message), scope["path"], message["status"])
            await send(message)

        error = rejection(scope)
        if error:
            await JSONResponse({"message": error[1]}, status_code=error[0])(
                scope, receive, protected
            )
            return
        await self.app(scope, receive, protected)
