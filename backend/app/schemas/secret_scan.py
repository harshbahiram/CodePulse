from pydantic import (
    BaseModel,
    Field,
    model_validator
)

from app.schemas.security import SecurityFinding

from app.schemas.intelligence import AnalyzerResult


class SecretScanStatistics(BaseModel):

    total_candidate_files: int = Field(
        default=0,
        ge=0
    )

    scanned_files: int = Field(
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

    scanned_bytes: int = Field(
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

    @model_validator(mode="after")
    def validate_statistics(self):

        if self.total_candidate_files != (
            self.scanned_files
            + self.skipped_files
            + self.failed_files
        ):

            raise ValueError(
                "Inconsistent secret scan file statistics"
            )

        if self.affected_files > self.scanned_files:

            raise ValueError(
                "Affected files exceed scanned files"
            )

        return self


class SecretScanResult(AnalyzerResult):

    findings: list[SecurityFinding] = Field(
        default_factory=list
    )

    statistics: SecretScanStatistics = Field(
        default_factory=SecretScanStatistics
    )

    tree_truncated: bool = False

    findings_truncated: bool = False

    scan_limit_reached: bool = False

    duration_ms: float = Field(
        default=0,
        ge=0
    )

    @model_validator(mode="after")
    def validate_result(self):

        if len(self.findings) != (
            self.statistics.total_findings
        ):

            raise ValueError(
                "Inconsistent secret finding count"
            )

        return self