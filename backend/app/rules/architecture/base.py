from app.rules.base import BaseRule

from app.schemas.finding import (
    FindingCategory,
    FindingConfidence,
    FindingEvidence,
    FindingLocation,
    FindingSeverity,
)

from app.schemas.architecture import (
    ArchitectureFinding,
    ArchitectureMetadata,
)


class BaseArchitectureRule(BaseRule):

    def create_architecture_finding(
        self,
        *,
        location: FindingLocation,
        description: str,
        recommendation: str,
        architecture: ArchitectureMetadata | None = None,
        evidence: list[FindingEvidence] | None = None,
        severity: FindingSeverity | None = None,
        confidence: FindingConfidence = FindingConfidence.MEDIUM,
    ) -> ArchitectureFinding:

        metadata = self.metadata

        if metadata.category != FindingCategory.ARCHITECTURE:
            raise ValueError(
                "Invalid architecture rule category"
            )

        return ArchitectureFinding(
            rule_id=metadata.rule_id,
            rule_version=metadata.version,
            title=metadata.name,
            description=description,
            category=FindingCategory.ARCHITECTURE,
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
            architecture=(
                architecture
                if architecture is not None
                else ArchitectureMetadata()
            ),
        )