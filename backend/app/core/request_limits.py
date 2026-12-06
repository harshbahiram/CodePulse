"""Bound authentication attempts, expensive repository requests, and JSON body size."""
from collections import OrderedDict
from threading import Lock
from time import monotonic

from starlette.responses import JSONResponse


class RequestLimits:
    def __init__(self, app, *, prefix, production, max_bytes=65536, window=60, clock=monotonic):
        self.app = app
        self.prefix = prefix
        self.production = production
        self.max_bytes = max_bytes
        self.window = window
        self.clock = clock
        self.buckets = OrderedDict()
        self.lock = Lock()

    def allowed(self, peer, group, limit):
        key = (peer, group)
        now = self.clock()
        with self.lock:
            while self.buckets and next(iter(self.buckets.values()))[0] + self.window <= now:
                self.buckets.popitem(last=False)
            if key not in self.buckets:
                if len(self.buckets) >= 8192:
                    return False
                self.buckets[key] = [now, 0]
            bucket = self.buckets[key]
            if bucket[1] >= limit:
                return False
            bucket[1] += 1
            return True

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in {"POST","PATCH","PUT"}:
            return await self.app(scope, receive, send)
        path = scope["path"]
        if self.production:
            group = None
            if path in {self.prefix+"/auth/register", self.prefix+"/auth/login"}:
                group = "account"
            elif path.startswith(self.prefix+"/repositories/"):
                group = "repository"
            if group and not self.allowed((scope.get("client") or ("unknown",))[0], group, 30):
                return await JSONResponse({"detail":"Request limit reached"}, status_code=429,
                                          headers={"Retry-After":str(self.window)})(scope, receive, send)
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > self.max_bytes:
                return await JSONResponse({"detail":"Request body too large"}, status_code=413)(scope, receive, send)
            body.extend(chunk)
            if not message.get("more_body"):
                break
        consumed = False
        async def bounded_receive():
            nonlocal consumed
            if consumed:
                return await receive()
            consumed = True
            return {"type":"http.request", "body":bytes(body), "more_body":False}
        await self.app(scope, bounded_receive, send)
