from abc import abstractmethod

from app.rules.base import BaseRule

from app.schemas.finding import (
    FindingCategory,
    FindingLocation,
    FindingEvidence,
    FindingSeverity,
    FindingConfidence
)

from app.schemas.security import (
    SecurityFinding,
    SecurityMetadata,
    SecurityScannerType,
    VulnerabilityReference
)

class BaseSecurityRule(BaseRule):

    @property
    @abstractmethod
    def cwe_ids(self) -> tuple[str, ...]:

        raise NotImplementedError

    @property
    def scanner(self) -> SecurityScannerType:

        return SecurityScannerType.CUSTOM_AST

    def create_security_finding(
        self,
        *,
        location: FindingLocation,
        description: str,
        recommendation: str,
        evidence: list[FindingEvidence] | None = None,
        severity: FindingSeverity | None = None,
        confidence: FindingConfidence = (
            FindingConfidence.MEDIUM
        )
    ) -> SecurityFinding:

        metadata = self.metadata

        if metadata.category != FindingCategory.SECURITY:

            raise ValueError(
                "Security rule must use security category"
            )

        references = [
            VulnerabilityReference(
                reference_type="cwe",
                identifier=cwe_id
            )

            for cwe_id in self.cwe_ids
        ]

        return SecurityFinding(
            rule_id=metadata.rule_id,

            rule_version=metadata.version,

            title=metadata.name,

            description=description,

            category=FindingCategory.SECURITY,

            finding_type=metadata.finding_type,

            severity=(
                severity or metadata.default_severity
            ),

            confidence=confidence,

            location=location,

            evidence=evidence or [],

            recommendation=recommendation,

            security=SecurityMetadata(
                scanner=self.scanner,

                scanner_rule_id=metadata.rule_id,

                references=references
            )
        )

