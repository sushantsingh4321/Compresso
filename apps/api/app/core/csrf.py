"""Origin verification for cookie-authenticated, state-changing requests.

Session cookies are ``SameSite=Lax``; in addition, any unsafe request that carries the
session cookie must present an ``Origin`` (or ``Referer``) from the allow-list.
Requests without the session cookie (e.g. future API-key clients) are unaffected.
"""

from __future__ import annotations

from urllib.parse import urlsplit

from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.errors import ErrorBody, ErrorResponse

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def _origin_of(url: str) -> str | None:
    parts = urlsplit(url)
    if not parts.scheme or not parts.netloc:
        return None
    return f"{parts.scheme}://{parts.netloc}"


class OriginCheckMiddleware:
    def __init__(self, app: ASGIApp, *, allowed_origins: list[str], cookie_name: str) -> None:
        self.app = app
        self.allowed = {o.rstrip("/") for o in allowed_origins}
        self.cookie_name = cookie_name.encode()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] in SAFE_METHODS:
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers") or [])
        cookie_header = headers.get(b"cookie", b"")
        if self.cookie_name + b"=" not in cookie_header:
            await self.app(scope, receive, send)
            return

        raw = headers.get(b"origin") or headers.get(b"referer") or b""
        origin = _origin_of(raw.decode("latin-1"))
        if origin is not None and origin in self.allowed:
            await self.app(scope, receive, send)
            return

        request_id = scope.get("state", {}).get("request_id")
        body = (
            ErrorResponse(
                error=ErrorBody(
                    code="origin_rejected",
                    message="Cross-origin request rejected.",
                    request_id=request_id,
                )
            )
            .model_dump_json()
            .encode()
        )
        await send(
            {
                "type": "http.response.start",
                "status": 403,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode()),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
