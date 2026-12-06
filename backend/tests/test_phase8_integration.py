from contextlib import nullcontext
from uuid import uuid4
from unittest.mock import Mock

import pytest

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app.database.connection import get_db
from postgres_fixture import test_database
from app.main import app
from app.services.scan_queue import claim
from app.worker import execute_job
from app.schemas.recommendation import ExecutiveSummary
from test_recommendation_schemas import example
from test_authentication import account
from test_intelligence_integration import FILES, REPOSITORY_URL, github_client


@pytest.mark.parametrize("all_categories", [False, True], ids=["performance", "full-audit"])
def test_postgres_authenticated_scan_history_and_exports(monkeypatch, request, test_database, all_categories):
    # PostgreSQL supports transactional DDL. All objects live in a unique schema
    # and disappear when the enclosing transaction rolls back, including on failures.
    monkeypatch.setitem(FILES, "app/job.py", "import time\nasync def job(): time.sleep(1)")
    if all_categories:
        monkeypatch.setitem(FILES, "app/a.py", "import hashlib\nfrom app import b\ndef digest(data): return hashlib.md5(data).hexdigest()")
        monkeypatch.setitem(FILES, "app/b.py", "from app import a\n")
        provider = Mock()
        def generate(_, evidence, schema):
            if schema is ExecutiveSummary:
                return schema(observations=[{"observation": "Review scanner evidence",
                              "finding_fingerprints": [evidence["findings"][0]["fingerprint"]]}],
                              quick_wins=[], long_term_improvements=[], limitations=["Static review only"])
            return schema(**(example() | {"finding_fingerprint": evidence["fingerprint"], "changes": []}))
        provider.generate.side_effect = generate
        monkeypatch.setattr("app.worker.GeminiProvider", lambda _: provider)
    github = request.getfixturevalue("github_client")
    with test_database.connect() as conn:
        outer = conn.begin()
        schema = "codepulse_test_" + uuid4().hex
        conn.execute(text(f'CREATE SCHEMA "{schema}"'))
        conn.execute(text(f'SET LOCAL search_path TO "{schema}"'))
        cfg = Config("alembic.ini")
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
        sessions = sessionmaker(conn, join_transaction_mode="create_savepoint")
        def connect():
            with sessions() as db:
                yield db
        app.dependency_overrides[get_db] = connect
        try:
            with TestClient(app) as client:
                headers = account(client)
                options = {"include_ai": True, "layer_policy_enabled": True} if all_categories else {"categories": ["performance"]}
                body = {"repository_url": REPOSITORY_URL, "options": options}
                ids = []
                for _ in range(2):
                    queued = client.post("/api/v1/scans", headers=headers, json=body)
                    assert queued.status_code == 202
                    scan_id = queued.json()["id"]
                    with sessions() as db:
                        lease = claim(db)
                    assert lease.scan_id == scan_id
                    execute_job(lease, sessions, lambda: nullcontext(github))
                    ids.append(scan_id)
                url = "/api/v1/scans/" + ids[-1]
                report = client.get(url + "/report", headers=headers).json()
                status = client.get(url + "/status", headers=headers).json()
                assert status["report_available"] and status["analyzer_statuses"]["performance"] == report["analyzers"]["performance"]["status"]
                assert report["scan"]["status"] == "partial"
                assert "performance" in report["assessments"]
                if all_categories:
                    assert set(report["analyzers"]) == {"retrieval","intelligence","code_quality","security","performance","architecture"}
                    assert set(report["assessments"]) == {"code_quality","security","performance","architecture"}
                    assert all(a["status"] != "failed" for a in report["analyzers"].values())
                    for category in report["assessments"]:
                        assert client.get(url + "/findings", params={"category":category}, headers=headers).json()["total"] > 0
                    advice = client.get(url + "/recommendations", headers=headers).json()["items"]
                    assert {r["kind"] for r in advice} == {"summary", "fix"}
                    assert next(r for r in advice if r["kind"]=="summary")["details"]["generated_by"] == "gemini"
                rows = client.get(url + "/findings?search=PERF-018", headers=headers).json()
                assert rows["total"] == 1 and rows["items"][0]["rule_id"] == "PERF-018"
                assert "sleep" in " ".join(row["tokens"] for row in rows["items"][0]["source_tokens"])
                comparison = client.get(url + "/compare/" + ids[0], headers=headers).json()
                assert rows["items"][0]["fingerprint"] in {row["current"] for row in comparison["persistent"]}
                if not all_categories:
                    assert len(comparison["persistent"]) == 1
                for fmt in ["csv", "json", "pdf"]:
                    response = client.get(url + "/export/" + fmt, headers=headers)
                    assert response.status_code == 200 and response.content
                    assert fmt in response.headers["Content-Disposition"]
                other = account(client, "other@example.test")
                overview = client.get("/api/v1/scans/overview", headers=headers).json()
                assert (overview["total_repositories"], overview["total_scans"]) == (1, 2)
                assert len(overview["health"]) == 1 and overview["health"][0]["scan_id"] == ids[-1]
                assert overview["health"][0]["assessments"]["performance"]["score"] == report["assessments"]["performance"]["score"]
                assert sum(row["count"] for row in overview["activity"]) == 2
                assert overview["high"] == report["severity_counts"].get("high", 0)
                assert client.get("/api/v1/scans/overview", headers=other).json()["total_scans"] == 0
                assert client.get(url + "/export/json", headers=other).status_code == 404
                assert client.get(url + "/compare/" + ids[0], headers=other).status_code == 404
        finally:
            app.dependency_overrides.pop(get_db)
            outer.rollback()
