"""Low-cardinality process metrics and allowlisted JSON events."""
import json
import logging
import re
from threading import Lock
from time import perf_counter
from uuid import uuid4

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse


logger = logging.getLogger("codepulse.events")
# Propagate to server/test handlers, or stderr when running the standalone worker.
if not logger.handlers:
    logger.addHandler(logging.StreamHandler())
logger.setLevel(logging.INFO)
lock = Lock()
counts = {"requests":0, "server_errors":0, "duration_ms":0.0}


def event(name, **fields):
    logger.info(json.dumps({"event":name, **fields}, separators=(",",":")))


def metrics():
    with lock:
        return dict(counts)


class ObserveRequests:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        supplied = Headers(scope=scope).get("x-request-id", "")
        identifier = supplied.lower() if re.fullmatch("[0-9a-fA-F]{32}", supplied) else uuid4().hex
        start = perf_counter()
        status = 500
        started = False
        async def respond(message):
            nonlocal status, started
            if message["type"] == "http.response.start":
                started = True
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = identifier
                headers["X-Content-Type-Options"] = "nosniff"
                headers["Cache-Control"] = "no-store"
            await send(message)
        try:
            await self.app(scope, receive, respond)
        except Exception as exc:
            event("request_error", request_id=identifier, error_type=type(exc).__name__)
            if started:
                raise
            await JSONResponse({"detail":"Internal server error"},status_code=500)(scope,receive,respond)
        finally:
            elapsed = round((perf_counter()-start)*1000,2)
            with lock:
                counts["requests"] += 1
                counts["server_errors"] += int(status>=500)
                counts["duration_ms"] = round(counts["duration_ms"]+elapsed,2)
            # Route templates exclude raw IDs, query strings and unmatched paths.
            event("http_request", request_id=identifier, route=getattr(scope.get("route"),"path","unmatched"),
                  status=status, duration_ms=elapsed)
