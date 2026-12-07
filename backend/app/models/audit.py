"""Persistent audit records. Repository ownership scopes all scan artifacts."""
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    JSON, Boolean, CheckConstraint, DateTime, Float, ForeignKey, ForeignKeyConstraint,
    Index, Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


def utcnow():
    return datetime.now(timezone.utc)


def identifier():
    return uuid4().hex


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=identifier)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    preferences: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LoginSession(Base):
    __tablename__ = "login_sessions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=identifier)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    access_digest: Mapped[str] = mapped_column(String(64), unique=True)
    refresh_digest: Mapped[str] = mapped_column(String(64), unique=True)
    access_expires: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    refresh_expires: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)


class Repository(Base):
    __tablename__ = "repositories"
    __table_args__ = (UniqueConstraint("owner_id", "full_name"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=identifier)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    full_name: Mapped[str] = mapped_column(String(256))
    url: Mapped[str] = mapped_column(String(512))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Snapshot(Base):
    __tablename__ = "repository_snapshots"
    __table_args__ = (UniqueConstraint("repository_id", "commit_sha", "branch"),
                      UniqueConstraint("repository_id", "id"))
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=identifier)
    repository_id: Mapped[str] = mapped_column(ForeignKey("repositories.id"))
    commit_sha: Mapped[str] = mapped_column(String(40))
    branch: Mapped[str] = mapped_column(String(255))
    details: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Scan(Base):
    __tablename__ = "scans"
    __table_args__ = (
        ForeignKeyConstraint(["repository_id", "snapshot_id"],
                             ["repository_snapshots.repository_id", "repository_snapshots.id"]),
        UniqueConstraint("repository_id", "request_key"),
        CheckConstraint("progress >= 0 AND progress <= 100"),
        CheckConstraint("status IN ('queued','running','completed','partial','failed','cancelled')"),
        Index("ix_scans_queue", "status", "created_at"),
        Index("ix_scans_history", "repository_id", "created_at"),
    )
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=identifier)
    repository_id: Mapped[str] = mapped_column(ForeignKey("repositories.id"))
    snapshot_id: Mapped[str | None] = mapped_column(String(32))
    request_key: Mapped[str | None] = mapped_column(String(100))
    options: Mapped[dict] = mapped_column(JSON)
    report_version: Mapped[str] = mapped_column(String(20), default="1.0")
    status: Mapped[str] = mapped_column(String(16), default="queued")
    stage: Mapped[str] = mapped_column(String(40), default="queued")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    lease_token: Mapped[str | None] = mapped_column(String(32))
    lease_expires: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_code: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AnalyzerExecution(Base):
    __tablename__ = "analyzer_executions"
    scan_id: Mapped[str] = mapped_column(ForeignKey("scans.id"), primary_key=True)
    name: Mapped[str] = mapped_column(String(40), primary_key=True)
    status: Mapped[str] = mapped_column(String(16))
    duration_ms: Mapped[float] = mapped_column(Float)
    result: Mapped[dict] = mapped_column(JSON)


class ScanFinding(Base):
    __tablename__ = "scan_findings"
    __table_args__ = (Index("ix_scan_findings_filter", "scan_id", "category", "severity"),)
    scan_id: Mapped[str] = mapped_column(ForeignKey("scans.id"), primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(64), primary_key=True)
    rule_id: Mapped[str] = mapped_column(String(50))
    path: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(32))
    severity: Mapped[str] = mapped_column(String(16))
    details: Mapped[dict] = mapped_column(JSON)


class ScanAssessment(Base):
    __tablename__ = "scan_assessments"
    scan_id: Mapped[str] = mapped_column(ForeignKey("scans.id"), primary_key=True)
    category: Mapped[str] = mapped_column(String(32), primary_key=True)
    details: Mapped[dict] = mapped_column(JSON)


class ScanRecommendation(Base):
    __tablename__ = "scan_recommendations"
    __table_args__ = (ForeignKeyConstraint(["scan_id", "fingerprint"],
                                          ["scan_findings.scan_id", "scan_findings.fingerprint"]),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=identifier)
    scan_id: Mapped[str] = mapped_column(ForeignKey("scans.id"), index=True)
    fingerprint: Mapped[str | None] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(24))
    details: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
