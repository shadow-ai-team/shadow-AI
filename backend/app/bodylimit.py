"""Reject request bodies bigger than MAX_BODY_BYTES (default 64 KB) with 413.

Real events are about 300 bytes, so 64 KB is a generous ceiling. This stops a single
request from filling the database or memory (red-team finding, Dec 2026).
Pure ASGI middleware, so it runs before FastAPI reads or parses the body.
"""
import json
import os

DEFAULT_LIMIT = 64 * 1024


def max_body_bytes() -> int:
    return int(os.getenv("MAX_BODY_BYTES", str(DEFAULT_LIMIT)))


async def _too_large(send) -> None:
    body = json.dumps({"detail": "request body too large"}).encode()
    await send({"type": "http.response.start", "status": 413,
                "headers": [(b"content-type", b"application/json"),
                            (b"content-length", str(len(body)).encode())]})
    await send({"type": "http.response.body", "body": body})


class BodySizeLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        limit = max_body_bytes()
        length = dict(scope.get("headers") or []).get(b"content-length")
        if length is not None:
            if not length.isdigit() or int(length) > limit:
                return await _too_large(send)
            return await self.app(scope, receive, send)
        # No Content-Length (chunked upload): read it ourselves, stop as soon as it is too big.
        chunks, size, more = [], 0, True
        while more:
            message = await receive()
            if message["type"] != "http.request":
                return
            chunk = message.get("body", b"")
            size += len(chunk)
            if size > limit:
                return await _too_large(send)
            chunks.append(chunk)
            more = message.get("more_body", False)
        whole, replayed = b"".join(chunks), False

        async def replay():
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": whole, "more_body": False}
            return await receive()

        return await self.app(scope, replay, send)
