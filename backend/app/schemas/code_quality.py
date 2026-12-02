from enum import Enum

from pydantic import (
    BaseModel,
    Field,
    model_validator
)

from app.schemas.intelligence import (
    AnalyzerResult
)

from app.schemas.finding import (
    Finding
)

from app.schemas.quality_metrics import (
    RepositoryQualityMetrics,
    QualityAssessment
)


class RuleExecutionStatus(str, Enum):

    SUCCESS = "success"

    PARTIAL = "partial"

    FAILED = "failed"

    SKIPPED = "skipped"

class RuleExecutionResult(BaseModel):

    rule_id: str

    rule_name: str

    status: RuleExecutionStatus

    analyzed_files: int = Field(ge=0)

    failed_files: int = Field(ge=0)

    total_findings: int = Field(ge=0)

    duration_ms: float = Field(ge=0)

    error_message: str | None = None

    findings_truncated: bool = False

class SeverityStatistics(BaseModel):

    critical: int = Field(default=0, ge=0)

    high: int = Field(default=0, ge=0)

    medium: int = Field(default=0, ge=0)

    low: int = Field(default=0, ge=0)

    info: int = Field(default=0, ge=0)

    @property
    def total(self) -> int:

        return (
            self.critical
            + self.high
            + self.medium
            + self.low
            + self.info
        )

class CodeQualityStatistics(BaseModel):

    total_candidate_files: int = Field(
        default=0,
        ge=0
    )

    analyzed_files: int = Field(
        default=0,
        ge=0
    )

    skipped_files: int = Field(
        default=0,
        ge=0
    )

    failed_files: int = Field(
        default=0,
        ge=0
    )

    total_rules: int = Field(
        default=0,
        ge=0
    )

    successful_rules: int = Field(
        default=0,
        ge=0
    )

    partial_rules: int = Field(
        default=0,
        ge=0
    )

    failed_rules: int = Field(
        default=0,
        ge=0
    )

    skipped_rules: int = Field(
        default=0,
        ge=0
    )

    total_findings: int = Field(
        default=0,
        ge=0
    )

    affected_files: int = Field(
        default=0,
        ge=0
    )

    severity_counts: SeverityStatistics = Field(
        default_factory=SeverityStatistics
    )

    finding_type_counts: dict[str, int] = Field(
        default_factory=dict
    )

    @model_validator(mode="after")
    def validate_statistics(self):

        if self.total_findings != self.severity_counts.total:

            raise ValueError(
                "Finding severity counts are inconsistent"
            )

        if self.total_rules != (
            self.successful_rules
            + self.partial_rules
            + self.failed_rules
            + self.skipped_rules
        ):

            raise ValueError(
                "Rule execution counts are inconsistent"
            )

        if self.total_candidate_files != (
            self.analyzed_files
            + self.skipped_files
            + self.failed_files
        ):

            raise ValueError(
                "File analysis counts are inconsistent"
            )

        return self

class CodeQualityAnalysisResult(AnalyzerResult):

    findings: list[Finding] = Field(
        default_factory=list
    )

    rule_results: list[RuleExecutionResult] = Field(
        default_factory=list
    )

    statistics: CodeQualityStatistics = Field(
        default_factory=CodeQualityStatistics
    )

    tree_truncated: bool = False

    findings_truncated: bool = False

    duration_ms: float = Field(
        default=0,
        ge=0
    )

    metrics: RepositoryQualityMetrics | None = None

    quality_assessment: QualityAssessment | None = None

    @model_validator(mode="after")
    def validate_report(self):

        if (
            len(self.findings)
            != self.statistics.total_findings
        ):

            raise ValueError(
                "Finding count does not match statistics"
            )

        if (
            len(self.rule_results)
            != self.statistics.total_rules
        ):

            raise ValueError(
                "Rule result count does not match statistics"
            )

        return self