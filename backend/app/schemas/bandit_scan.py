from pydantic import (
    BaseModel,
    Field,
    model_validator
)

from app.schemas.intelligence import AnalyzerResult

from app.schemas.security import SecurityFinding


class BanditScanStatistics(BaseModel):

    total_candidate_files: int = Field(
        default=0,
        ge=0
    )

    submitted_files: int = Field(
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
                "Invalid Bandit file statistics"
            )

        if self.submitted_files != (
            self.scanned_files
            + self.failed_files
        ):

            raise ValueError(
                "Invalid submitted file statistics"
            )

        if self.affected_files > self.scanned_files:

            raise ValueError(
                "Invalid affected file count"
            )

        return self


class BanditScanResult(AnalyzerResult):

    findings: list[SecurityFinding] = Field(
        default_factory=list
    )

    statistics: BanditScanStatistics = Field(
        default_factory=BanditScanStatistics
    )

    tree_truncated: bool = False

    scan_limit_reached: bool = False

    findings_truncated: bool = False

    duration_ms: float = Field(
        default=0,
        ge=0
    )

    @model_validator(mode="after")
    def validate_findings(self):

        if len(self.findings) != (
            self.statistics.total_findings
        ):

            raise ValueError(
                "Invalid Bandit finding count"
            )

        return self