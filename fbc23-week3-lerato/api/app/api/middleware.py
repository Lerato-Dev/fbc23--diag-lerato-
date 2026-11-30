"""Request logging middleware: one line per request with method, path, status and duration."""

import logging
import time
from collections.abc import Awaitable, Callable

from fastapi import Request, Response

logger = logging.getLogger("app.requests")


async def log_requests(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    start = time.perf_counter()
    # If the route crashes, call_next raises instead of returning a response.
    # The outermost error handler then sends a 500, so 500 is logged here.
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        duration_ms = (time.perf_counter() - start) * 1000
        logger.info(
            "%s %s %s %.1fms", request.method, request.url.path, status_code, duration_ms
        )
