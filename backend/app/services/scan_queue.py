"""PostgreSQL-backed jobs. The scan row is the queue and the ownership fence."""
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import and_, or_, select, update
from sqlalchemy.orm import Session

from app.models.audit import Scan, identifier, utcnow


MAX_ATTEMPTS = 3
JOB_TIMEOUT_SECONDS = 600
TERMINAL = {"completed", "partial", "failed", "cancelled"}


class LostLease(Exception):
    pass


@dataclass(frozen=True)
class Lease:
    scan_id: str
    token: str


def claim(db: Session) -> Lease | None:
    now = utcnow()
    expired = and_(Scan.status == "running", Scan.lease_expires <= now)
    db.execute(update(Scan).where(expired, Scan.attempts >= MAX_ATTEMPTS).values(
        status="failed", stage="failed", finished_at=now, lease_token=None,
        lease_expires=None, error_code="WORKER_TIMEOUT"))
    eligible = or_(Scan.status == "queued", expired)
    row = db.scalar(select(Scan).where(eligible, Scan.attempts < MAX_ATTEMPTS)
                    .order_by(Scan.created_at, Scan.id).limit(1).with_for_update(skip_locked=True))
    if row is None:
        db.commit()
        return None
    lease = Lease(row.id, identifier())
    changed = db.execute(update(Scan).where(Scan.id == row.id, eligible, Scan.attempts == row.attempts)
                         .values(status="running", stage="starting", progress=1,
                                 attempts=Scan.attempts + 1, started_at=row.started_at or now,
                                 lease_token=lease.token, lease_expires=now + timedelta(seconds=JOB_TIMEOUT_SECONDS))
                         .execution_options(synchronize_session=False))
    db.commit()
    return lease if changed.rowcount else None


def active(lease):
    return (Scan.id == lease.scan_id, Scan.status == "running", Scan.lease_token == lease.token,
            Scan.lease_expires > utcnow())


def progress(db, lease, stage, percent):
    changed = db.execute(update(Scan).where(*active(lease)).values(stage=stage, progress=percent))
    if not changed.rowcount:
        db.rollback()
        raise LostLease()
    db.commit()


def release_failure(db, lease, *, retryable=True):
    row = db.scalar(select(Scan).where(*active(lease)).with_for_update())
    if row is None:
        db.rollback()
        return
    row.status = "queued" if retryable and row.attempts < MAX_ATTEMPTS else "failed"
    row.stage = row.status
    row.lease_token = row.lease_expires = None
    if row.status == "failed":
        row.finished_at = utcnow()
        row.error_code = "SCAN_EXECUTION_FAILED"
    else:
        row.progress = 0
    db.commit()


def cancel(db, scan_id):
    db.execute(update(Scan).where(Scan.id == scan_id, Scan.status.in_(["queued", "running"]))
               .values(status="cancelled", stage="cancelled", finished_at=utcnow(),
                       lease_token=None, lease_expires=None))
    db.commit()
