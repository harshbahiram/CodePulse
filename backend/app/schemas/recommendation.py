from pathlib import PurePosixPath, PureWindowsPath
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.finding import FindingConfidence


Prose = Annotated[str, Field(min_length=1, max_length=1500)]
Steps = Annotated[list[Prose], Field(min_length=1, max_length=8)]
Fingerprint = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class GeneratedModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def validate_repo_path(value: str) -> str:
    if not isinstance(value, str) or value != value.strip():
        raise ValueError("Invalid repository file path")
    path = PurePosixPath(value)
    if (path.is_absolute() or PureWindowsPath(value).drive or "\\" in value or ":" in value
            or any(p in {"", ".", ".."} for p in value.split("/"))
            or any(ord(c) < 32 or ord(c) == 127 for c in value)):
        raise ValueError("Expected a relative repository file path")
    return value


class SuggestedChange(GeneratedModel):
    path: str = Field(min_length=1, max_length=512)
    replacement_example: str = Field(min_length=1, max_length=4000)
    verification_status: Literal["unverified"] = "unverified"
    _validate_path = field_validator("path", mode="before")(validate_repo_path)


class FindingExplanation(GeneratedModel):
    finding_fingerprint: Fingerprint
    explanation: Prose
    root_cause: Prose
    technical_impact: Prose
    business_impact: Prose
    uncertainty: Prose
    confidence: FindingConfidence


class FixRecommendation(FindingExplanation):
    solution: Prose
    implementation_steps: Steps
    fix_priority: Literal["immediate", "high", "normal", "low"]
    estimated_effort: Literal["small", "medium", "large", "unknown"]
    changes: list[SuggestedChange] = Field(max_length=3)
    alternatives: list[Prose] = Field(max_length=3)
    side_effects: list[Prose] = Field(max_length=5)
    verification_steps: Steps


class SummaryItem(GeneratedModel):
    observation: Prose
    finding_fingerprints: list[Fingerprint] = Field(min_length=1, max_length=10)


class ExecutiveSummary(GeneratedModel):
    observations: list[SummaryItem] = Field(max_length=10)
    quick_wins: list[SummaryItem] = Field(max_length=5)
    long_term_improvements: list[SummaryItem] = Field(max_length=5)
    limitations: Steps
