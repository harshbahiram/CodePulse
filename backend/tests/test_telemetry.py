import re

from fastapi.testclient import TestClient

from app.main import app
from app.api.routes import health
from test_audit_storage import store
from test_authentication import client


def test_request_ids_and_metrics_omit_query_values(caplog):
    with TestClient(app) as http:
        response = http.get("/api/v1/health?value=private-fixture",headers={"X-Request-ID":"invalid-private"})
        assert re.fullmatch("[a-f0-9]{32}", response.headers["x-request-id"])
        assert response.headers["cache-control"] == "no-store"
        metrics = http.get("/api/v1/health/metrics", headers={"X-Request-ID":"f"*32})
        assert metrics.headers["x-request-id"] == "f"*32 and metrics.json()["requests"] >= 1
        records = " ".join(r.getMessage() for r in caplog.records if r.name=="codepulse.events")
        assert "http_request" in records and "private" not in records


def test_readiness_on_redis_failure(client,monkeypatch):
    assert client.get("/api/v1/health/ready").status_code == 200
    monkeypatch.setattr(health,"redis_status",lambda:"unavailable")
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 503 and response.json()["redis"]=="unavailable"
