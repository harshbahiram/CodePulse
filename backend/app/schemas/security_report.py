from datetime import datetime

from pydantic import (
    BaseModel,
    Field,
    SerializeAsAny,
    model_validator,
)

from app.schemas.intelligence import (
    AnalyzerResult,
    AnalysisStatus,
    AnalysisWarning,
)

from app.schemas.intelligence_report import (
    ContentRetrievalStatistics,
)

from app.schemas.repository import RepositorySnapshot

from app.schemas.repository_tree import RepositoryTreeStatistics

from app.schemas.security import SecurityFinding

from app.schemas.security_assessment import (
    SecurityAssessment,
    SecurityFindingGroup,
)

from app.schemas.dependency_security import (
    DependencyVulnerabilityDetails,
)


class SecurityScannerReports(BaseModel):

    custom_ast: SerializeAsAny[AnalyzerResult]

    secrets: SerializeAsAny[AnalyzerResult]

    bandit: SerializeAsAny[AnalyzerResult]

    dependencies: SerializeAsAny[AnalyzerResult]


class SecurityPipelineResult(BaseModel):

    status: AnalysisStatus

    scanners: SecurityScannerReports

    findings: list[SecurityFinding] = Field(
        default_factory=list
    )

    finding_groups: list[SecurityFindingGroup] = Field(
        default_factory=list
    )

    dependency_vulnerabilities: list[
        DependencyVulnerabilityDetails
    ] = Field(default_factory=list)

    assessment: SecurityAssessment

    warnings: list[AnalysisWarning] = Field(
        default_factory=list
    )

    findings_truncated: bool = False

    duration_ms: float = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_pipeline(self):

        if len(self.findings) != (
            self.assessment.unique_findings
        ):
            raise ValueError(
                "Invalid security pipeline finding count"
            )

        if len(self.finding_groups) != len(self.findings):
            raise ValueError(
                "Invalid security finding group count"
            )

        finding_ids = {
            finding.fingerprint
            for finding in self.findings
        }

        group_ids = {
            group.primary_finding.fingerprint
            for group in self.finding_groups
        }

        if finding_ids != group_ids:
            raise ValueError(
                "Security finding groups do not match findings"
            )

        if len(finding_ids) != len(self.findings):
            raise ValueError(
                "Duplicate primary finding fingerprints"
            )

        return self


class RepositorySecurityReport(BaseModel):

    report_version: str = "1.0.0"

    generated_at: datetime

    duration_ms: float = Field(default=0, ge=0)

    status: AnalysisStatus

    snapshot: RepositorySnapshot

    tree_statistics: RepositoryTreeStatistics

    tree_truncated: bool = False

    content_retrieval: ContentRetrievalStatistics

    assessment: SecurityAssessment

    findings: list[SecurityFinding] = Field(
        default_factory=list
    )

    finding_groups: list[SecurityFindingGroup] = Field(
        default_factory=list
    )

    dependency_vulnerabilities: list[
        DependencyVulnerabilityDetails
    ] = Field(default_factory=list)

    scanners: SecurityScannerReports

    warnings: list[AnalysisWarning] = Field(
        default_factory=list
    )

    findings_truncated: bool = False

    @model_validator(mode="after")
    def validate_report(self):

        if len(self.findings) != (
            self.assessment.unique_findings
        ):
            raise ValueError(
                "Invalid repository security finding count"
            )

        if len(self.finding_groups) != len(self.findings):
            raise ValueError(
                "Invalid repository security group count"
            )

        return self