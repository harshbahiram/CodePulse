from sqlalchemy import select

from app.models.audit import (
    AnalyzerExecution, Repository, Scan, ScanAssessment, ScanFinding, ScanRecommendation, Snapshot, utcnow,
)
from app.services.scan_queue import active, LostLease


def resolve_snapshot(db, repository_id, snapshot):
    fields = dict(repository_id=repository_id, branch=snapshot.branch.name, commit_sha=snapshot.commit.sha)
    query = select(Snapshot).filter_by(**fields)
    existing = db.scalar(query)
    if existing:
        return existing
    details = snapshot.model_dump(mode="json", include={
        "repository": {"full_name", "html_url", "default_branch", "language", "size", "stargazers_count"},
        "branch": {"name", "protected"}, "commit": {"sha", "tree_sha", "committed_at", "html_url"}})
    result = Snapshot(**fields, details=details)
    db.add(result)
    db.flush()
    return result


def persist(db, lease, result):
    """Publish every artifact and the terminal state together or roll back all."""
    try:
        scan = db.scalar(select(Scan).where(*active(lease)).with_for_update())
        if scan is None:
            raise LostLease()
        # Serialize same-repository snapshot creation inside the publication transaction.
        repo = db.scalar(select(Repository).where(Repository.id == scan.repository_id).with_for_update())
        if repo.full_name.casefold() != result.snapshot.repository.full_name.casefold():
            raise ValueError("Repository snapshot mismatch")
        scan.snapshot_id = resolve_snapshot(db, repo.id, result.snapshot).id
        incomplete = any(result.retrieval[k] for k in ("failed_files", "skipped_files", "limit_reached", "tree_truncated"))
        db.add(AnalyzerExecution(scan_id=scan.id, name="retrieval", status="partial" if incomplete else "success",
                                duration_ms=result.retrieval["duration_ms"], result=result.retrieval))
        for name, section in result.sections.items():
            db.add(AnalyzerExecution(scan_id=scan.id, name=name, status=section.status.value,
                                    duration_ms=section.duration_ms, result=section.details))
            if section.assessment is not None:
                db.add(ScanAssessment(scan_id=scan.id, category=name, details=section.assessment))
        for f in result.findings:
            details = f.model_dump(mode="json")
            if f.fingerprint in result.source_tokens:
                details["source_tokens"] = result.source_tokens[f.fingerprint]
            db.add(ScanFinding(scan_id=scan.id, fingerprint=f.fingerprint, category=f.category.value,
                               severity=f.severity.value, rule_id=f.rule_id, path=f.location.file_path,
                               details=details))
        db.flush()
        for item in result.recommendations:
            db.add(ScanRecommendation(scan_id=scan.id, **item))
        scan.status = scan.stage = result.status
        scan.progress = 100
        scan.finished_at = utcnow()
        scan.lease_token = scan.lease_expires = None
        if result.status == "failed":
            scan.error_code = "ANALYZERS_FAILED"
        db.commit()
    except Exception:
        db.rollback()
        raise
