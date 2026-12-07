from enum import Enum

from pydantic import BaseModel, Field, model_validator

from app.schemas.finding import (
    Finding,
    FindingCategory,
)

from app.schemas.intelligence import AnalyzerResult


class PerformanceDimension(str, Enum):
    ALGORITHMIC = "algorithmic"
    DATABASE = "database"
    MEMORY = "memory"
    RESOURCE = "resource"
    ASYNCHRONOUS = "asynchronous"
    REDUNDANCY = "redundancy"


class ComplexityEstimate(str, Enum):
    CONSTANT = "O(1)"
    LOGARITHMIC = "O(log n)"
    LINEAR = "O(n)"
    LINEARITHMIC = "O(n log n)"
    QUADRATIC = "O(n^2)"
    CUBIC = "O(n^3)"
    EXPONENTIAL = "O(2^n)"
    UNKNOWN = "unknown"


class PerformanceImpact(str, Enum):
    CPU = "cpu"
    MEMORY = "memory"
    DATABASE = "database"
    NETWORK = "network"
    IO = "io"
    LATENCY = "latency"
    RESOURCE = "resource"


class PerformanceMetadata(BaseModel):
    dimension: PerformanceDimension

    impacts: list[PerformanceImpact] = Field(
        default_factory=list,
        max_length=7,
    )

    estimated_time_complexity: ComplexityEstimate = (
        ComplexityEstimate.UNKNOWN
    )

    estimated_space_complexity: ComplexityEstimate = (
        ComplexityEstimate.UNKNOWN
    )

    loop_depth: int | None = Field(
        default=None,
        ge=0,
    )

    requires_runtime_verification: bool = True

    @model_validator(mode="after")
    def validate_metadata(self):
        if len(self.impacts) != len(set(self.impacts)):
            raise ValueError("Duplicate performance impacts")

        return self


class PerformanceFinding(Finding):
    category: FindingCategory = FindingCategory.PERFORMANCE

    performance: PerformanceMetadata

    @model_validator(mode="after")
    def validate_performance_category(self):
        if self.category != FindingCategory.PERFORMANCE:
            raise ValueError(
                "Performance finding requires performance category"
            )

        return self


class PerformanceSeverityStatistics(BaseModel):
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


class PerformanceAnalysisStatistics(BaseModel):
    total_candidate_files: int = Field(default=0, ge=0)
    analyzed_files: int = Field(default=0, ge=0)
    excluded_files: int = Field(default=0, ge=0)
    skipped_files: int = Field(default=0, ge=0)
    failed_files: int = Field(default=0, ge=0)

    total_findings: int = Field(default=0, ge=0)
    affected_files: int = Field(default=0, ge=0)

    severity_counts: PerformanceSeverityStatistics = Field(
        default_factory=PerformanceSeverityStatistics
    )

    dimension_counts: dict[str, int] = Field(
        default_factory=dict
    )

    rule_counts: dict[str, int] = Field(
        default_factory=dict
    )

    @model_validator(mode="after")
    def validate_statistics(self):
        expected_total = (
            self.analyzed_files
            + self.excluded_files
            + self.skipped_files
            + self.failed_files
        )

        if self.total_candidate_files != expected_total:
            raise ValueError("Invalid performance file statistics")

        if self.affected_files > self.analyzed_files:
            raise ValueError("Invalid affected file count")

        if self.total_findings != self.severity_counts.total:
            raise ValueError("Invalid severity counts")

        allowed_dimensions = {
            dimension.value
            for dimension in PerformanceDimension
        }

        if not set(self.dimension_counts) <= allowed_dimensions:
            raise ValueError("Unknown performance dimension")

        for counts in (
            self.dimension_counts,
            self.rule_counts,
        ):
            if any(count < 0 for count in counts.values()):
                raise ValueError("Negative finding count")

            if sum(counts.values()) != self.total_findings:
                raise ValueError("Invalid finding statistics")

        return self


class PerformanceAnalysisResult(AnalyzerResult):
    report_version: str = "1.0.0"

    findings: list[PerformanceFinding] = Field(
        default_factory=list
    )

    statistics: PerformanceAnalysisStatistics = Field(
        default_factory=PerformanceAnalysisStatistics
    )

    enabled_rules: int = Field(default=0, ge=0)

    tree_truncated: bool = False
    analysis_limit_reached: bool = False
    findings_truncated: bool = False

    duration_ms: float = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_result(self):
        if len(self.findings) != self.statistics.total_findings:
            raise ValueError("Invalid performance finding count")

        fingerprints = [
            finding.fingerprint
            for finding in self.findings
        ]

        if len(fingerprints) != len(set(fingerprints)):
            raise ValueError("Duplicate performance findings")

        affected_paths = {
            finding.location.file_path
            for finding in self.findings
        }

        if len(affected_paths) != self.statistics.affected_files:
            raise ValueError("Invalid affected file statistics")

        return self