from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from sqlalchemy import asc, case, desc, func, select
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.audit import (
    AnalyzerExecution, Repository, Scan, ScanAssessment, ScanFinding, ScanRecommendation, Snapshot, User, utcnow,
)
from app.schemas.finding import FindingCategory, FindingSeverity
from app.schemas.scan import ScanRequest
from app.services.authentication import current_user, owned_scan
from app.services.scan_queue import cancel
from app.services.scan_comparison import compare_findings
from app.services.report_export import export_data, render_export
from app.utils.github_url import parse_github_url


router = APIRouter(prefix="/scans", tags=["Scans"])
Database = Annotated[Session, Depends(get_db)]
Owner = Annotated[User, Depends(current_user)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]
Status = Literal["queued", "running", "completed", "partial", "failed", "cancelled"]


def scan_info(scan, repo):
    def utc(value):
        return value.replace(tzinfo=timezone.utc) if value and value.tzinfo is None else value
    started = utc(scan.started_at)
    finished = utc(scan.finished_at)
    return dict(id=scan.id, repository_id=repo.id, repository=repo.full_name, repository_url=repo.url,
                status=scan.status, stage=scan.stage, progress=scan.progress, options=scan.options,
                created_at=utc(scan.created_at), started_at=started, finished_at=finished,
                elapsed_seconds=max(0, ((finished or utcnow()) - started).total_seconds()) if started else 0,
                error_code=scan.error_code, report_version=scan.report_version, report_available=bool(scan.snapshot_id))


def page(db, query, offset, limit, render):
    count = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    return {"total": count, "offset": offset, "limit": limit,
            "items": [render(row) for row in db.execute(query.offset(offset).limit(limit))]}


@router.post("", status_code=202)
def create_scan(request: ScanRequest, db: Database, user: Owner,
                idempotency_key: Annotated[str | None, Header(min_length=1, max_length=100)] = None):
    name = parse_github_url(str(request.repository_url)).full_name.lower()
    options = request.model_dump(mode="json")
    options["repository_url"] = f"https://github.com/{name}"
    # The per-owner lock serializes concurrent repository creation and idempotency checks.
    db.scalar(select(User.id).where(User.id == user.id).with_for_update())
    repo = db.scalar(select(Repository).where(Repository.owner_id == user.id, Repository.full_name == name))
    if repo is None:
        repo = Repository(owner_id=user.id, full_name=name, url=options["repository_url"])
        db.add(repo)
        db.flush()
    if idempotency_key:
        existing = db.scalar(select(Scan).where(Scan.repository_id == repo.id, Scan.request_key == idempotency_key))
        if existing:
            if existing.options != options:
                raise HTTPException(409, "Idempotency key already used for different scan options")
            return scan_info(existing, repo)
    active_jobs = db.scalar(select(func.count(Scan.id)).join(Repository)
                            .where(Repository.owner_id == user.id, Scan.status.in_(("queued","running"))))
    if active_jobs >= 10:
        raise HTTPException(429, "Active scan limit reached", headers={"Retry-After":"30"})
    scan = Scan(repository_id=repo.id, request_key=idempotency_key, options=options)
    db.add(scan)
    db.commit()
    return scan_info(scan, repo)


@router.get("")
def history(db: Database, user: Owner, limit: Limit = 25, offset: Offset = 0,
            status: Status | None = None, repository: str | None = None,
            since: datetime | None = None, until: datetime | None = None,
            order: Literal["newest", "oldest"] = "newest"):
    query = select(Scan, Repository).join(Repository).where(Repository.owner_id == user.id)
    if status:
        query = query.where(Scan.status == status)
    if repository:
        query = query.where(Repository.full_name == repository.casefold())
    if since:
        query = query.where(Scan.created_at >= since)
    if until:
        query = query.where(Scan.created_at <= until)
    direction = desc if order == "newest" else asc
    return page(db, query.order_by(direction(Scan.created_at), direction(Scan.id)),
                offset, limit, lambda row: scan_info(*row))


@router.get("/overview")
def overview(db: Database, user: Owner):
    owned = select(Scan, Repository).join(Repository).where(Repository.owner_id == user.id)
    recent = db.execute(owned.order_by(Scan.created_at.desc(), Scan.id.desc()).limit(8))
    ranked = (select(Scan.id, Scan.repository_id, Repository.full_name, Scan.created_at, Snapshot.branch,
                     func.row_number().over(partition_by=Scan.repository_id,
                                            order_by=(Scan.created_at.desc(), Scan.id.desc())).label("rank"))
              .join(Repository, Repository.id == Scan.repository_id)
              .join(Snapshot, Snapshot.id == Scan.snapshot_id)
              .where(Repository.owner_id == user.id).cte("ranked_reports"))
    severity = dict(db.execute(select(ScanFinding.severity, func.count())
                    .join(ranked, ranked.c.id == ScanFinding.scan_id)
                    .where(ranked.c.rank == 1, ScanFinding.severity.in_(("critical", "high")))
                    .group_by(ScanFinding.severity)).all())
    displayed = (select(ranked.c.repository_id).where(ranked.c.rank == 1)
                 .order_by(ranked.c.created_at.desc(), ranked.c.id.desc()).limit(12))
    scores = db.execute(select(ranked, ScanAssessment.category, ScanAssessment.details)
                        .outerjoin(ScanAssessment, ScanAssessment.scan_id == ranked.c.id)
                        .where(ranked.c.rank <= 2, ranked.c.repository_id.in_(displayed))
                        .order_by(ranked.c.rank, ranked.c.created_at.desc(), ranked.c.id.desc(), ScanAssessment.category))
    health, improvements = {}, []
    for row in scores:
        current = health.setdefault(row.repository_id, dict(repository=row.full_name, scan_id=row.id,
                                                           branch=row.branch, assessments={}))
        if row.details is None:
            continue
        assessment = {key: row.details.get(key) for key in ("status", "score", "grade", "scoring_version")}
        if row.rank == 1:
            current["assessments"][row.category] = assessment
            continue
        latest = current["assessments"].get(row.category, {})
        if (current["branch"] == row.branch and latest.get("status") == assessment["status"] == "complete"
                and latest["scoring_version"] == assessment["scoring_version"]
                and latest["score"] > assessment["score"]):
            improvements.append(dict(repository=row.full_name, category=row.category,
                                     previous=assessment["score"], current=latest["score"]))
    start = utcnow().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=6)
    day = func.date(Scan.created_at)
    activity = db.execute(select(day, func.count()).join(Repository)
                          .where(Repository.owner_id == user.id, Scan.created_at >= start).group_by(day))
    by_day = {str(date): count for date, count in activity}
    dates = [(start + timedelta(days=i)).date().isoformat() for i in range(7)]
    return dict(total_repositories=db.scalar(select(func.count(Repository.id)).where(Repository.owner_id == user.id)),
                total_scans=db.scalar(select(func.count()).select_from(owned.subquery())),
                critical=severity.get("critical", 0), high=severity.get("high", 0),
                recent=[scan_info(*row) for row in recent], health=list(health.values()), improvements=improvements,
                activity=[dict(date=date, count=by_day.get(date, 0)) for date in dates])


@router.get("/{scan_id}")
@router.get("/{scan_id}/status")
def scan_status(scan_id: str, db: Database, user: Owner):
    scan = owned_scan(db, user.id, scan_id)
    result = scan_info(scan, db.get(Repository, scan.repository_id))
    if scan.snapshot_id:
        result["analyzer_statuses"] = dict(db.execute(select(AnalyzerExecution.name, AnalyzerExecution.status)
                                           .where(AnalyzerExecution.scan_id == scan.id)).all())
    return result


@router.post("/{scan_id}/cancel")
def cancel_scan(scan_id: str, db: Database, user: Owner):
    scan = owned_scan(db, user.id, scan_id)
    cancel(db, scan.id)
    return scan_info(scan, db.get(Repository, scan.repository_id))


def persisted_report(db, scan):
    if not scan.snapshot_id:
        raise HTTPException(409, "Scan report unavailable")
    snapshot = db.get(Snapshot, scan.snapshot_id)
    executions = db.scalars(select(AnalyzerExecution).where(AnalyzerExecution.scan_id == scan.id)
                            .order_by(AnalyzerExecution.name))
    summaries = db.scalars(select(ScanAssessment).where(ScanAssessment.scan_id == scan.id))
    severity = db.execute(select(ScanFinding.severity, func.count()).where(ScanFinding.scan_id == scan.id)
                          .group_by(ScanFinding.severity))
    return {"scan": scan_info(scan, db.get(Repository, scan.repository_id)), "snapshot": snapshot.details,
            "analyzers": {r.name: {"status": r.status, "duration_ms": r.duration_ms, "result": r.result}
                          for r in executions}, "assessments": {a.category: a.details for a in summaries},
            "severity_counts": dict(severity.all())}


@router.get("/{scan_id}/report")
def report(scan_id: str, db: Database, user: Owner):
    return persisted_report(db, owned_scan(db, user.id, scan_id))


@router.get("/{scan_id}/findings")
def findings(scan_id: str, db: Database, user: Owner, limit: Limit = 25, offset: Offset = 0,
             severity: FindingSeverity | None = None, category: FindingCategory | None = None,
             path: str | None = None, search: Annotated[str | None, Query(max_length=150)] = None):
    owned_scan(db, user.id, scan_id)
    query = select(ScanFinding).where(ScanFinding.scan_id == scan_id)
    if severity:
        query = query.where(ScanFinding.severity == severity.value)
    if category:
        query = query.where(ScanFinding.category == category.value)
    if path:
        query = query.where(ScanFinding.path == path)
    if search:
        query = query.where(ScanFinding.rule_id.icontains(search, autoescape=True)
                            | ScanFinding.path.icontains(search, autoescape=True)
                            | ScanFinding.details["title"].as_string().icontains(search, autoescape=True))
    rank = case({s.value: i for i, s in enumerate(FindingSeverity)}, value=ScanFinding.severity, else_=5)
    query = query.order_by(rank, ScanFinding.path, ScanFinding.fingerprint)
    return page(db, query, offset, limit, lambda row: row[0].details)


@router.get("/{scan_id}/recommendations")
def recommendations(scan_id: str, db: Database, user: Owner):
    owned_scan(db, user.id, scan_id)
    items = db.scalars(select(ScanRecommendation).where(ScanRecommendation.scan_id == scan_id)
                       .order_by(ScanRecommendation.created_at, ScanRecommendation.id))
    return {"items": [{"kind": r.kind, "fingerprint": r.fingerprint, "details": r.details} for r in items]}


@router.get("/{scan_id}/compare/{previous_id}")
def compare(scan_id: str, previous_id: str, db: Database, user: Owner):
    current = owned_scan(db, user.id, scan_id)
    previous = owned_scan(db, user.id, previous_id)
    if current.repository_id != previous.repository_id or current.id == previous.id:
        raise HTTPException(422, "Select two scans of the same repository")
    if previous.created_at > current.created_at:
        raise HTTPException(422, "Comparison baseline must be the earlier scan")
    reports = [persisted_report(db, s) for s in (previous, current)]
    old, new = reports
    complete = {k for k, v in new["analyzers"].items() if v["status"] == "success"}
    if not current.options.get("options", {}).get("layer_policy_enabled"):
        complete.discard("architecture")
    rows = [list(db.scalars(select(ScanFinding.details).where(ScanFinding.scan_id == s.id)))
            for s in (previous, current)]
    result = compare_findings(*rows, analyzed_paths=set(new["analyzers"]["retrieval"]["result"]["parsed_paths"]),
                              complete_categories=complete)
    result["commits"] = [r["snapshot"]["commit"]["sha"] for r in reports]
    changed = set(result["new"] + result["resolved"] + result["unverified"])
    result["finding_labels"] = {f["fingerprint"]: {"rule": f["rule_id"], "path": f["location"]["file_path"],
                                                   "line": f["location"]["start_line"], "severity": f["severity"]}
                                for group in rows for f in group if f["fingerprint"] in changed}
    result["assessments"] = {k: {"previous": old["assessments"].get(k), "current": new["assessments"].get(k)}
                             for k in sorted(old["assessments"].keys() | new["assessments"].keys())}
    return result


@router.get("/{scan_id}/export/{format}")
def export(scan_id: str, format: Literal["pdf", "json", "csv"], db: Database, user: Owner):
    scan = owned_scan(db, user.id, scan_id)
    report = persisted_report(db, scan)
    rank = case({s.value: i for i, s in enumerate(FindingSeverity)}, value=ScanFinding.severity, else_=5)
    rows = db.scalars(select(ScanFinding.details).where(ScanFinding.scan_id == scan_id)
                      .order_by(rank, ScanFinding.path, ScanFinding.fingerprint))
    advice = db.scalars(select(ScanRecommendation).where(ScanRecommendation.scan_id == scan_id)
                        .order_by(ScanRecommendation.created_at, ScanRecommendation.id)).all()
    body, media_type = render_export(export_data(report, rows, advice), format)
    return Response(body, media_type=media_type, headers={
        "Content-Disposition": f'attachment; filename="codepulse-{scan.id}.{format}"',
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})
