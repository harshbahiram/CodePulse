from contextlib import nullcontext

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.models.audit import AnalyzerExecution, Repository, Scan, ScanFinding, ScanRecommendation, Snapshot, User
from app.schemas.scan import ScanOptions, ScanRequest
from app.services.scan_queue import claim
from app.worker import execute_job
from test_audit_storage import store
from test_intelligence_integration import FILES, REPOSITORY_URL, github_client


@pytest.fixture
def work(store, monkeypatch):
    monkeypatch.setitem(FILES, "app/wait.py", "import time\nasync def job(): time.sleep(1)")
    sessions = sessionmaker(store)
    with sessions() as db:
        owner = User(email="worker@example.test", password_hash="fixture")
        db.add(owner)
        db.flush()
        repo = Repository(owner_id=owner.id, full_name="example/sample", url=REPOSITORY_URL)
        db.add(repo)
        db.flush()
        request = ScanRequest(repository_url=REPOSITORY_URL, options=ScanOptions(categories=["performance"]))
        scan = Scan(repository_id=repo.id, options=request.model_dump(mode="json"))
        db.add(scan)
        db.commit()
        lease = claim(db)
    return sessions, lease


def test_worker_publishes_once(work, github_client):
    sessions, lease = work
    for _ in range(2):
        execute_job(lease, sessions, lambda: nullcontext(github_client))
    with sessions() as db:
        scan = db.get(Scan, lease.scan_id)
        assert scan.status == "partial" and scan.progress == 100 and scan.finished_at
        assert db.get(Snapshot, scan.snapshot_id).commit_sha == "a"*40
        findings = db.scalars(select(ScanFinding)).all()
        assert [f.rule_id for f in findings] == ["PERF-018"]
        assert sorted(db.scalars(select(AnalyzerExecution.name))) == ["performance", "retrieval"]
        assert scan.lease_token is None


def test_failure_during_publication_rolls_back(work, github_client, monkeypatch):
    from app.services.scan_pipeline import ScanPipeline
    sessions, lease = work
    original = ScanPipeline.run
    def invalid(self, *args):
        result = original(self, *args)
        result.recommendations.append({"kind": "fix", "fingerprint": "0"*64, "details": {}})
        return result
    monkeypatch.setattr(ScanPipeline, "run", invalid)
    execute_job(lease, sessions, lambda: nullcontext(github_client))
    with sessions() as db:
        assert db.get(Scan, lease.scan_id).status == "queued"
        for model in (Snapshot, AnalyzerExecution, ScanFinding, ScanRecommendation):
            assert db.scalar(select(model)) is None
