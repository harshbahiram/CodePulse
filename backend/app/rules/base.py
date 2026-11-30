from abc import ABC, abstractmethod

from dataclasses import dataclass

from pydantic import BaseModel, Field

from app.parsers.python_parser import (
    ParsedPythonFile
)

from app.schemas.finding import (
    Finding,
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence,
    FindingLocation,
    FindingEvidence
)


class RuleMetadata(BaseModel):

    rule_id: str = Field(
        pattern=r"^[A-Z][A-Z0-9]*-[0-9]{3,}$"
    )

    name: str = Field(min_length=1)

    description: str = Field(min_length=1)

    category: FindingCategory

    finding_type: FindingType

    default_severity: FindingSeverity

    version: str = "1.0.0"

    enabled: bool = True

@dataclass(frozen=True, slots=True)
class RuleContext:

    parsed_file: ParsedPythonFile

class BaseRule(ABC):

    @property
    @abstractmethod
    def metadata(self) -> RuleMetadata:

        raise NotImplementedError

    @abstractmethod
    def analyze(
        self,
        context: RuleContext
    ) -> list[Finding]:

        raise NotImplementedError

    def create_finding(
        self,
        *,
        location: FindingLocation,
        description: str,
        recommendation: str,
        evidence: list[FindingEvidence] | None = None,
        severity: FindingSeverity | None = None,
        confidence: FindingConfidence = (
            FindingConfidence.HIGH
        )
    ) -> Finding:

        metadata = self.metadata

        return Finding(
            rule_id=metadata.rule_id,

            rule_version=metadata.version,

            title=metadata.name,

            description=description,

            category=metadata.category,

            finding_type=metadata.finding_type,

            severity=(
                severity
                or metadata.default_severity
            ),

            confidence=confidence,

            location=location,

            evidence=evidence or [],

            recommendation=recommendation
        )