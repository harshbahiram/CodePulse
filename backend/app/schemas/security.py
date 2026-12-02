from enum import Enum
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    model_validator
)

from app.schemas.finding import (
    Finding,
    FindingCategory
)

from app.schemas.intelligence import AnalyzerResult

from app.schemas.code_quality import (
    SeverityStatistics,
    RuleExecutionResult
)

class SecurityScannerType(str, Enum):

    CUSTOM_AST = "custom_ast"

    SECRET_SCANNER = "secret_scanner"

    BANDIT = "bandit"

    OSV = "osv"

class VulnerabilityReference(BaseModel):

    reference_type: Literal[
        "cwe",
        "cve",
        "osv",
        "ghsa"
    ]

    identifier: str = Field(
        min_length=1,
        max_length=200
    )

    @model_validator(mode="after")
    def validate_identifier(self):

        import re

        if self.reference_type == "cwe":

            if not re.fullmatch(
                r"CWE-[1-9]\d*",
                self.identifier
            ):

                raise ValueError(
                    "Invalid CWE identifier"
                )

        elif self.reference_type == "cve":

            if not re.fullmatch(
                r"CVE-\d{4}-\d{4,}",
                self.identifier
            ):

                raise ValueError(
                    "Invalid CVE identifier"
                )

        elif self.reference_type == "ghsa":

            if not re.fullmatch(
                r"GHSA-[23456789cfghjmpqrvwx]{4}-"
                r"[23456789cfghjmpqrvwx]{4}-"
                r"[23456789cfghjmpqrvwx]{4}",
                self.identifier
            ):

                raise ValueError(
                    "Invalid GHSA identifier"
                )

        return self

class SecurityMetadata(BaseModel):

    scanner: SecurityScannerType

    scanner_rule_id: str | None = Field(
        default=None,
        max_length=100
    )

    references: list[VulnerabilityReference] = Field(
        default_factory=list,
        max_length=50
    )

    cvss_score: float | None = Field(
        default=None,
        ge=0,
        le=10
    )

    cvss_version: Literal[
        "2.0",
        "3.0",
        "3.1",
        "4.0"
    ] | None = None

    cvss_source: str | None = Field(
        default=None,
        max_length=200
    )

    @model_validator(mode="after")
    def validate_cvss(self):

        values = (
            self.cvss_score,
            self.cvss_version,
            self.cvss_source
        )

        if any(value is not None for value in values):

            if not all(
                value is not None
                for value in values
            ):

                raise ValueError(
                    "CVSS score, version and source "
                    "must be provided together"
                )

        return self

class SecurityFinding(Finding):

    category: FindingCategory = (
        FindingCategory.SECURITY
    )

    security: SecurityMetadata

    @model_validator(mode="after")
    def validate_security_category(self):

        if self.category != FindingCategory.SECURITY:

            raise ValueError(
                "Security findings must use "
                "the security category"
            )

        return self

class SecurityAnalysisStatistics(BaseModel):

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

    finding_type_counts: dict[
        str,
        int
    ] = Field(default_factory=dict)

    scanner_finding_counts: dict[
        str,
        int
    ] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_statistics(self):

        if self.total_candidate_files != (
            self.analyzed_files
            + self.skipped_files
            + self.failed_files
        ):

            raise ValueError(
                "Inconsistent file statistics"
            )

        if self.total_findings != (
            self.severity_counts.total
        ):

            raise ValueError(
                "Inconsistent severity statistics"
            )

        for counts in (
            self.finding_type_counts,
            self.scanner_finding_counts
        ):

            if any(
                count < 0
                for count in counts.values()
            ):

                raise ValueError(
                    "Finding counts cannot be negative"
                )

            if sum(counts.values()) != self.total_findings:

                raise ValueError(
                    "Inconsistent finding counts"
                )

        if self.affected_files > self.analyzed_files:

            raise ValueError(
                "Affected files exceed analyzed files"
            )

        return self

class SecurityAnalysisResult(AnalyzerResult):

    findings: list[SecurityFinding] = Field(
        default_factory=list
    )

    rule_results: list[RuleExecutionResult] = Field(
        default_factory=list
    )

    statistics: SecurityAnalysisStatistics = Field(
        default_factory=SecurityAnalysisStatistics
    )

    tree_truncated: bool = False

    findings_truncated: bool = False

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
                "Finding count does not match statistics"
            )

        return self

