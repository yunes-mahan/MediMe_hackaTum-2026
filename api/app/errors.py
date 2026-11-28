"""Unexpected errors as readable JSON, with CORS headers.

Starlette's own last-resort handler (ServerErrorMiddleware) sits outside every
middleware, CORS included, so a crash reaches the browser without CORS headers
and the web app only sees "Failed to fetch". This middleware is registered
inside CORSMiddleware, so CORS adds its headers to the 500 like to any response.
"""
from __future__ import annotations

import logging

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger(__name__)

GENERIC_MESSAGE = "Something went wrong. Please try again."


class UnexpectedErrorMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = False

        async def tracking_send(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, tracking_send)
        except Exception:
            logger.exception("Unexpected error on %s %s", scope.get("method"), scope.get("path"))
            if started:  # part of the response is already out: nothing sensible left to send
                raise
            await JSONResponse({"detail": GENERIC_MESSAGE}, status_code=500)(scope, receive, send)
