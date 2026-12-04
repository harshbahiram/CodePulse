from enum import Enum

from pydantic import BaseModel, Field, model_validator

from app.schemas.finding import (
    Finding,
    FindingCategory,
    SeverityStatistics,
)

from app.schemas.intelligence import AnalyzerResult


class PerformanceImpact(str, Enum):
    CPU = "cpu"
    MEMORY = "memory"
    DATABASE = "database"
    NETWORK = "network"
    DISK_IO = "disk_io"
    CONCURRENCY = "concurrency"
    RESOURCE_MANAGEMENT = "resource_management"
    UNKNOWN = "unknown"


class ComplexityEstimate(str, Enum):
    CONSTANT = "O(1)"
    LOGARITHMIC = "O(log n)"
    LINEAR = "O(n)"
    LINEARITHMIC = "O(n log n)"
    QUADRATIC = "O(n^2)"
    CUBIC = "O(n^3)"
    EXPONENTIAL = "O(2^n)"
    UNKNOWN = "unknown"


class PerformanceMetadata(BaseModel):
    impact: PerformanceImpact = PerformanceImpact.UNKNOWN

    estimated_complexity: ComplexityEstimate = (
        ComplexityEstimate.UNKNOWN
    )

    suggested_complexity: ComplexityEstimate | None = None

    operation: str | None = Field(
        default=None,
        max_length=200,
    )

    metric_name: str | None = None

    observed_value: float | None = Field(
        default=None,
        ge=0,
        allow_inf_nan=False,
    )

    threshold_value: float | None = Field(
        default=None,
        ge=0,
        allow_inf_nan=False,
    )


class PerformanceFinding(Finding):
    category: FindingCategory = FindingCategory.PERFORMANCE

    performance: PerformanceMetadata = Field(
        default_factory=PerformanceMetadata
    )

    @model_validator(mode="after")
    def validate_performance_category(self):
        if self.category != FindingCategory.PERFORMANCE:
            raise ValueError(
                "Invalid performance finding category"
            )

        return self


class FilePerformanceMetrics(BaseModel):
    file_path: str = Field(min_length=1)

    total_loops: int = Field(default=0, ge=0)
    nested_loops: int = Field(default=0, ge=0)
    maximum_loop_depth: int = Field(default=0, ge=0)

    database_query_candidates: int = Field(default=0, ge=0)
    database_queries_in_loops: int = Field(default=0, ge=0)

    blocking_async_operations: int = Field(default=0, ge=0)

    resource_creation_candidates: int = Field(default=0, ge=0)
    unmanaged_resource_candidates: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_metrics(self):
        if self.nested_loops > self.total_loops:
            raise ValueError("Invalid nested loop count")

        if self.maximum_loop_depth > self.total_loops:
            raise ValueError("Invalid maximum loop depth")

        if self.total_loops and self.maximum_loop_depth == 0:
            raise ValueError("Missing loop depth")

        if (
            self.database_queries_in_loops
            > self.database_query_candidates
        ):
            raise ValueError(
                "Invalid database query count"
            )

        if (
            self.unmanaged_resource_candidates
            > self.resource_creation_candidates
        ):
            raise ValueError(
                "Invalid unmanaged resource count"
            )

        return self


class PerformanceAnalysisStatistics(BaseModel):
    total_candidate_files: int = Field(default=0, ge=0)
    analyzed_files: int = Field(default=0, ge=0)
    skipped_files: int = Field(default=0, ge=0)
    failed_files: int = Field(default=0, ge=0)

    total_findings: int = Field(default=0, ge=0)
    affected_files: int = Field(default=0, ge=0)

    severity_counts: SeverityStatistics = Field(
        default_factory=SeverityStatistics
    )

    @model_validator(mode="after")
    def validate_statistics(self):
        if self.total_candidate_files != (
            self.analyzed_files
            + self.skipped_files
            + self.failed_files
        ):
            raise ValueError(
                "Invalid performance file statistics"
            )

        if self.total_findings != self.severity_counts.total:
            raise ValueError(
                "Invalid performance severity count"
            )

        if self.affected_files > self.analyzed_files:
            raise ValueError(
                "Invalid affected file count"
            )

        return self


class PerformanceAnalysisResult(AnalyzerResult):
    findings: list[PerformanceFinding] = Field(
        default_factory=list
    )

    file_metrics: list[FilePerformanceMetrics] = Field(
        default_factory=list
    )

    statistics: PerformanceAnalysisStatistics = Field(
        default_factory=PerformanceAnalysisStatistics
    )

    tree_truncated: bool = False
    findings_truncated: bool = False
    analysis_limit_reached: bool = False

    duration_ms: float = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_result(self):
        if len(self.findings) != self.statistics.total_findings:
            raise ValueError(
                "Invalid performance finding count"
            )

        return self