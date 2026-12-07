"""Run with python -m app.worker. Each claimed job runs in a time-limited child."""
import argparse
import multiprocessing
import time

from sqlalchemy import select

from app.core.config import settings
from app.core.telemetry import event
from app.database.connection import SessionLocal
from app.integrations.gemini import GeminiProvider
from app.integrations.github.client import GitHubClient
from app.integrations.github.exceptions import GitHubNotFoundError, GitHubPermissionError
from app.models.audit import Scan
from app.schemas.scan import ScanRequest
from app.services.exceptions import RepositoryServiceError
from app.services.scan_persistence import persist
from app.services.scan_pipeline import ScanPipeline
from app.services.scan_queue import active, claim, JOB_TIMEOUT_SECONDS, LostLease, progress, release_failure


def execute_job(lease, sessions=SessionLocal, client_factory=GitHubClient):
    with sessions() as db:
        scan = db.scalar(select(Scan).where(*active(lease)))
        if scan is None:
            return
        options = scan.options
    def checkpoint(stage, percent):
        with sessions() as db:
            progress(db, lease, stage, percent)
        event("scan_progress", scan_id=lease.scan_id, stage=stage, progress=percent)
    try:
        request = ScanRequest.model_validate(options)
        with client_factory() as github:
            result = ScanPipeline(github, GeminiProvider(settings)).run(request, checkpoint)
        with sessions() as db:
            persist(db, lease, result)
        event("scan_finished", scan_id=lease.scan_id, status=result.status)
    except LostLease:
        event("scan_lease_lost", scan_id=lease.scan_id)
        return
    except Exception as exc:
        event("scan_error", scan_id=lease.scan_id, error_type=type(exc).__name__)
        with sessions() as db:
            permanent = isinstance(exc, (ValueError, GitHubNotFoundError, GitHubPermissionError, RepositoryServiceError))
            release_failure(db, lease, retryable=not permanent)


def work_once():
    with SessionLocal() as db:
        lease = claim(db)
    if lease is None:
        return False
    child = multiprocessing.get_context("spawn").Process(target=execute_job, args=(lease,))
    child.start()
    try:
        child.join(JOB_TIMEOUT_SECONDS)
    finally:
        if child.is_alive():
            child.terminate()
            child.join(5)
            if child.is_alive():
                child.kill()
                child.join()
        exit_code = child.exitcode
        child.close()
    if exit_code:
        with SessionLocal() as db:
            release_failure(db, lease)
    return True


def main():
    parser = argparse.ArgumentParser(description="CodePulse scan worker")
    parser.add_argument("--once", action="store_true", help="Process at most one queued job")
    args = parser.parse_args()
    while True:
        worked = work_once()
        if args.once:
            break
        if not worked:
            time.sleep(1)


if __name__ == "__main__":
    main()
