from app.rules.base import BaseRule

from app.schemas.finding import (
    FindingCategory,
    FindingConfidence,
    FindingEvidence,
    FindingLocation,
    FindingSeverity,
)

from app.schemas.performance import (
    PerformanceFinding,
    PerformanceMetadata,
)


class BasePerformanceRule(BaseRule):

    def create_performance_finding(
        self,
        *,
        location: FindingLocation,
        description: str,
        recommendation: str,
        performance: PerformanceMetadata | None = None,
        evidence: list[FindingEvidence] | None = None,
        severity: FindingSeverity | None = None,
        confidence: FindingConfidence = FindingConfidence.MEDIUM,
    ) -> PerformanceFinding:

        metadata = self.metadata

        if metadata.category != FindingCategory.PERFORMANCE:
            raise ValueError(
                "Invalid performance rule category"
            )

        return PerformanceFinding(
            rule_id=metadata.rule_id,
            rule_version=metadata.version,
            title=metadata.name,
            description=description,
            category=FindingCategory.PERFORMANCE,
            finding_type=metadata.finding_type,
            severity=(
                severity
                if severity is not None
                else metadata.default_severity
            ),
            confidence=confidence,
            location=location,
            recommendation=recommendation,
            evidence=evidence or [],
            performance=(
                performance
                if performance is not None
                else PerformanceMetadata()
            ),
        )