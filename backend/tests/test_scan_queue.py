from datetime import timedelta

import pytest
from sqlalchemy.orm import Session

from app.models.audit import User, Repository, Scan, utcnow
from app.services.scan_queue import claim, progress, release_failure, cancel, LostLease, MAX_ATTEMPTS
from test_audit_storage import store


def enqueue(db):
    u = User(email="queue@example.test", password_hash="fixture")
    db.add(u)
    db.flush()
    repo = Repository(owner_id=u.id, full_name="sample/job", url="https://github.com/sample/job")
    db.add(repo)
    db.flush()
    scan = Scan(repository_id=repo.id, options={})
    db.add(scan)
    db.commit()
    return scan.id


def test_claim_progress_cancel_and_stale_worker(store):
    with Session(store) as db:
        scan_id = enqueue(db)
        lease = claim(db)
        assert lease.scan_id == scan_id and claim(db) is None
        progress(db, lease, "performance", 70)
        assert db.get(Scan, scan_id).progress == 70
        cancel(db, scan_id)
        with pytest.raises(LostLease):
            progress(db, lease, "persisting", 95)
        release_failure(db, lease)
        assert db.get(Scan, scan_id).status == "cancelled"


def test_retries_and_lost_workers_are_bounded(store):
    with Session(store) as db:
        scan_id = enqueue(db)
        first = claim(db)
        release_failure(db, first)
        second = claim(db)
        row = db.get(Scan, scan_id)
        row.lease_expires = utcnow() - timedelta(seconds=1)
        db.commit()
        last = claim(db)
        assert len({first.token, second.token, last.token}) == MAX_ATTEMPTS
        with pytest.raises(LostLease):
            progress(db, second, "obsolete", 20)
        row.lease_expires = utcnow() - timedelta(seconds=1)
        db.commit()
        assert claim(db) is None
        assert row.status == "failed" and row.error_code == "WORKER_TIMEOUT"
