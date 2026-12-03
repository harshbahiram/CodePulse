from pydantic import (
    BaseModel,
    Field,
    model_validator
)

from app.schemas.intelligence import AnalyzerResult

from app.schemas.security import SecurityFinding


class DependencySecurityStatistics(BaseModel):

    total_dependencies: int = Field(
        default=0,
        ge=0
    )

    eligible_dependencies: int = Field(
        default=0,
        ge=0
    )

    skipped_dependencies: int = Field(
        default=0,
        ge=0
    )

    scanned_dependencies: int = Field(
        default=0,
        ge=0
    )

    failed_dependencies: int = Field(
        default=0,
        ge=0
    )

    unique_packages_queried: int = Field(
        default=0,
        ge=0
    )

    advisories_retrieved: int = Field(
        default=0,
        ge=0
    )

    vulnerable_dependencies: int = Field(
        default=0,
        ge=0
    )

    total_findings: int = Field(
        default=0,
        ge=0
    )

    @model_validator(mode="after")
    def validate_statistics(self):

        if self.total_dependencies != (
            self.eligible_dependencies
            + self.skipped_dependencies
        ):

            raise ValueError(
                "Invalid dependency statistics"
            )

        if self.eligible_dependencies != (
            self.scanned_dependencies
            + self.failed_dependencies
        ):

            raise ValueError(
                "Invalid scan statistics"
            )

        if self.vulnerable_dependencies > (
            self.scanned_dependencies
        ):

            raise ValueError(
                "Invalid vulnerable dependency count"
            )

        return self


class DependencyVulnerabilityDetails(BaseModel):

    package_name: str

    ecosystem: str

    declared_version: str

    manifest_path: str

    advisory_id: str

    fixed_versions: list[str] = Field(
        default_factory=list,
        max_length=100
    )

    finding_fingerprint: str


class DependencySecurityResult(AnalyzerResult):

    findings: list[SecurityFinding] = Field(
        default_factory=list
    )

    vulnerabilities: list[
        DependencyVulnerabilityDetails
    ] = Field(
        default_factory=list
    )

    statistics: DependencySecurityStatistics = Field(
        default_factory=DependencySecurityStatistics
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
                "Invalid dependency finding count"
            )

        if len(self.vulnerabilities) != len(
            self.findings
        ):

            raise ValueError(
                "Invalid vulnerability detail count"
            )

        return self