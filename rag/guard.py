"""Small single-process ASGI guard. Reject expensive requests before multipart parsing."""

import asyncio
from collections import OrderedDict, deque
from secrets import compare_digest
from time import monotonic
from urllib.parse import urlsplit

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse

from .documents import MAX_PDF


class Guard:
    def __init__(self, app, key, limit):
        self.app, self.key, self.limit = app, key, limit
        self.windows = OrderedDict()

    def allowed(self, client):
        now = monotonic()
        times = self.windows.pop(client, deque())
        while times and times[0] <= now - 60:
            times.popleft()
        self.windows[client] = times
        if len(self.windows) > 4096:
            self.windows.popitem(last=False)
        if len(times) >= self.limit:
            return False
        times.append(now)
        return True

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        api = scope["path"].startswith("/api/")

        async def secure_send(message):
            if message["type"] == "http.response.start":
                h = MutableHeaders(scope=message)
                h["X-Content-Type-Options"] = "nosniff"
                h["X-Frame-Options"] = "DENY"
                h["Referrer-Policy"] = "no-referrer"
                if api:
                    h["Cache-Control"] = "no-store"
                if scope["path"] not in ("/docs", "/redoc", "/docs/oauth2-redirect"):
                    h["Content-Security-Policy"] = (
                        "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
                    )
            await send(message)

        async def reject(status, detail, headers=None):
            return await JSONResponse({"detail": detail}, status, headers)(
                scope, receive, secure_send
            )

        if api:
            headers = Headers(scope=scope)
            client = (scope.get("client") or ("local",))[0]
            if not self.allowed(client):
                return await reject(
                    429,
                    "Rate limit reached. Wait a minute and retry.",
                    {"Retry-After": "60"},
                )
            if self.key and not compare_digest(
                headers.get("x-api-key", "").encode(), self.key.encode()
            ):
                return await reject(401, "Enter your workspace API key.")
            if "origin" in headers:
                try:
                    same_host = urlsplit(headers["origin"]).netloc == headers.get(
                        "host"
                    )
                except ValueError:
                    same_host = False
                if not same_host:
                    return await reject(403, "Use the same origin as the API.")
            if scope["method"] == "POST":
                maximum = (
                    MAX_PDF + 65536 if scope["path"] == "/api/documents" else 16384
                )
                length = headers.get("content-length", "0")
                if not length.isdecimal() or len(length) > 12 or int(length) > maximum:
                    return await reject(413, "Request body is too large.")
                # Bound streamed bodies too, even if the client omits Content-Length.
                body = bytearray()
                try:
                    async with asyncio.timeout(20):
                        while True:
                            message = await receive()
                            if message["type"] == "http.disconnect":
                                return
                            if len(body) + len(message["body"]) > maximum:
                                return await reject(413, "Request body is too large.")
                            body.extend(message["body"])
                            if not message.get("more_body"):
                                break
                except TimeoutError:
                    return await reject(408, "Request body timed out.")
                pending = True

                async def replay():
                    nonlocal pending
                    if pending:
                        pending = False
                        return {
                            "type": "http.request",
                            "body": bytes(body),
                            "more_body": False,
                        }
                    return await receive()

                return await self.app(scope, replay, secure_send)
        return await self.app(scope, receive, secure_send)
