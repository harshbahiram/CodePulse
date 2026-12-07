from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app.core.request_limits import RequestLimits


def test_expensive_request_limit_body_limit_and_window():
    now = [0]
    api = FastAPI()
    api.add_middleware(RequestLimits, prefix="/api", production=True, max_bytes=8, clock=lambda: now[0])

    @api.post("/api/auth/login")
    async def login(request: Request):
        return {"size": len(await request.body())}

    with TestClient(api) as client:
        assert client.post("/api/auth/login", content=b"123456789").status_code == 413
        for _ in range(29):
            assert client.post("/api/auth/login", content=b"hello").json() == {"size":5}
        limit = client.post("/api/auth/login", headers={"X-Forwarded-For":"test-client"})
        assert limit.status_code == 429 and limit.headers["retry-after"] == "60"
        now[0] = 60
        assert client.post("/api/auth/login").status_code == 200
