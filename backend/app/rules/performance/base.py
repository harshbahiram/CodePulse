from abc import abstractmethod

from app.core.performance_policy import (
    PERFORMANCE_RULE_PREFIX,
)

from app.rules.base import BaseRule

from app.schemas.finding import (
    FindingCategory,
    FindingConfidence,
    FindingSeverity,
    FindingLocation,
    FindingEvidence,
)

from app.schemas.performance import (
    PerformanceFinding,
    PerformanceMetadata,
    PerformanceDimension,
    PerformanceImpact,
    ComplexityEstimate,
)


class BasePerformanceRule(BaseRule):

    @property
    @abstractmethod
    def dimension(self) -> PerformanceDimension:
        raise NotImplementedError

    def create_performance_finding(
        self,
        *,
        location: FindingLocation,
        description: str,
        recommendation: str,
        evidence: list[FindingEvidence] | None = None,
        severity: FindingSeverity | None = None,
        confidence: FindingConfidence = FindingConfidence.MEDIUM,
        impacts: list[PerformanceImpact] | None = None,
        time_complexity: ComplexityEstimate = (
            ComplexityEstimate.UNKNOWN
        ),
        space_complexity: ComplexityEstimate = (
            ComplexityEstimate.UNKNOWN
        ),
        loop_depth: int | None = None,
    ) -> PerformanceFinding:

        metadata = self.metadata

        if metadata.category != FindingCategory.PERFORMANCE:
            raise ValueError(
                "Invalid performance rule category"
            )

        if not metadata.rule_id.startswith(
            PERFORMANCE_RULE_PREFIX
        ):
            raise ValueError(
                "Invalid performance rule identifier"
            )

        return PerformanceFinding(
            rule_id=metadata.rule_id,
            rule_version=metadata.version,
            title=metadata.name,
            description=description,

            category=FindingCategory.PERFORMANCE,
            finding_type=metadata.finding_type,

            severity=severity or metadata.default_severity,
            confidence=confidence,

            location=location,
            evidence=evidence or [],
            recommendation=recommendation,

            performance=PerformanceMetadata(
                dimension=self.dimension,
                impacts=impacts or [],
                estimated_time_complexity=time_complexity,
                estimated_space_complexity=space_complexity,
                loop_depth=loop_depth,
                requires_runtime_verification=True,
            ),
        )