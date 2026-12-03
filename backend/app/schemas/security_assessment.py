from enum import Enum

from pydantic import (
    BaseModel,
    Field,
    model_validator,
)

from app.schemas.finding import FindingSeverity

from app.schemas.security import (
    SecurityFinding,
    SecurityScannerType,
)

from app.schemas.intelligence import AnalysisStatus


class SecurityGrade(str, Enum):

    A = "A"
    B = "B"
    C = "C"
    D = "D"
    E = "E"


class SecurityRiskLevel(str, Enum):

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    MINIMAL = "minimal"
    UNKNOWN = "unknown"


class SecurityAssessmentStatus(str, Enum):

    COMPLETE = "complete"
    PROVISIONAL = "provisional"
    UNAVAILABLE = "unavailable"


class ScannerCoverage(BaseModel):

    scanner: SecurityScannerType

    status: AnalysisStatus

    applicable: bool = True

    total_items: int = Field(default=0, ge=0)

    analyzed_items: int = Field(default=0, ge=0)

    skipped_items: int = Field(default=0, ge=0)

    failed_items: int = Field(default=0, ge=0)

    findings_truncated: bool = False

    coverage_incomplete: bool = False

    @model_validator(mode="after")
    def validate_coverage(self):

        if self.total_items != (
            self.analyzed_items
            + self.skipped_items
            + self.failed_items
        ):
            raise ValueError(
                "Invalid scanner coverage statistics"
            )

        if not self.applicable and self.total_items:
            raise ValueError(
                "Non-applicable scanner cannot have items"
            )

        if not self.applicable and (
            self.status != AnalysisStatus.SKIPPED
            or self.findings_truncated
            or self.coverage_incomplete
        ):
            raise ValueError(
                "Invalid non-applicable scanner state"
            )

        if (
            self.status == AnalysisStatus.SUCCESS
            and (
                self.skipped_items
                or self.failed_items
                or self.findings_truncated
                or self.coverage_incomplete
            )
        ):
            raise ValueError(
                "Successful scanner has incomplete coverage"
            )

        return self

    @property
    def coverage_percentage(self) -> float | None:

        if not self.applicable or self.total_items == 0:
            return None

        return round(
            self.analyzed_items
            / self.total_items
            * 100,
            2,
        )


class SecurityFindingGroup(BaseModel):

    primary_finding: SecurityFinding

    supporting_findings: list[SecurityFinding] = Field(
        default_factory=list
    )

    scanners: list[SecurityScannerType] = Field(
        default_factory=list
    )

    @property
    def occurrence_count(self) -> int:

        return 1 + len(self.supporting_findings)


class SecurityDeduplicationResult(BaseModel):

    groups: list[SecurityFindingGroup] = Field(
        default_factory=list
    )

    original_findings: int = Field(default=0, ge=0)

    unique_findings: int = Field(default=0, ge=0)

    duplicate_findings: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_counts(self):

        if self.unique_findings != len(self.groups):
            raise ValueError(
                "Invalid unique finding count"
            )

        if self.original_findings != (
            self.unique_findings
            + self.duplicate_findings
        ):
            raise ValueError(
                "Invalid deduplication statistics"
            )

        if self.original_findings != sum(
            group.occurrence_count
            for group in self.groups
        ):
            raise ValueError(
                "Invalid finding group counts"
            )

        return self

    @property
    def findings(self) -> list[SecurityFinding]:

        return [
            group.primary_finding
            for group in self.groups
        ]


class SecuritySeverityCounts(BaseModel):

    critical: int = Field(default=0, ge=0)

    high: int = Field(default=0, ge=0)

    medium: int = Field(default=0, ge=0)

    low: int = Field(default=0, ge=0)

    info: int = Field(default=0, ge=0)

    unknown_dependency_severity: int = Field(
        default=0,
        ge=0,
    )

    @property
    def total(self) -> int:

        return (
            self.critical
            + self.high
            + self.medium
            + self.low
            + self.info
        )


class SecurityPriorityFinding(BaseModel):

    fingerprint: str

    rule_id: str

    title: str

    severity: FindingSeverity

    file_path: str

    start_line: int = Field(ge=1)

    penalty: float = Field(ge=0)


class SecurityAssessment(BaseModel):

    scoring_version: str = "1.0.0"

    status: SecurityAssessmentStatus

    score: float | None = Field(
        default=None,
        ge=0,
        le=100,
    )

    grade: SecurityGrade | None = None

    risk_level: SecurityRiskLevel

    total_penalty: float = Field(default=0, ge=0)

    coverage_percentage: float | None = Field(
        default=None,
        ge=0,
        le=100,
    )

    original_findings: int = Field(default=0, ge=0)

    unique_findings: int = Field(default=0, ge=0)

    duplicate_findings: int = Field(default=0, ge=0)

    severity_counts: SecuritySeverityCounts = Field(
        default_factory=SecuritySeverityCounts
    )

    scanner_coverage: list[ScannerCoverage] = Field(
        default_factory=list
    )

    priority_findings: list[
        SecurityPriorityFinding
    ] = Field(default_factory=list)

    reasons: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_assessment(self):

        if self.status == (
            SecurityAssessmentStatus.UNAVAILABLE
        ):
            if self.score is not None or self.grade is not None:
                raise ValueError(
                    "Unavailable assessment cannot have a score"
                )

        elif self.score is None or self.grade is None:
            raise ValueError(
                "Available assessment requires score and grade"
            )

        if self.original_findings != (
            self.unique_findings
            + self.duplicate_findings
        ):
            raise ValueError(
                "Invalid assessment finding counts"
            )

        if self.severity_counts.total != (
            self.unique_findings
        ):
            raise ValueError(
                "Invalid severity statistics"
            )

        if (
            self.severity_counts.unknown_dependency_severity
            > self.severity_counts.info
        ):
            raise ValueError(
                "Invalid unknown severity count"
            )

        scanners = [
            item.scanner
            for item in self.scanner_coverage
        ]

        if len(scanners) != len(set(scanners)):
            raise ValueError(
                "Duplicate scanner coverage"
            )

        return self