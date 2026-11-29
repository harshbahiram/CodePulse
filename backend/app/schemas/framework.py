from enum import Enum

from pydantic import BaseModel, Field

from app.schemas.intelligence import AnalyzerResult


class EvidenceType(str, Enum):

    DEPENDENCY = "dependency"

    SOURCE_IMPORT = "source_import"

    CONFIGURATION = "configuration"


class ConfidenceLevel(str, Enum):

    HIGH = "high"

    MEDIUM = "medium"

    LOW = "low"


class FrameworkEvidence(BaseModel):

    evidence_type: EvidenceType

    file_path: str = Field(min_length=1)

    detail: str = Field(min_length=1)


class FrameworkDetection(BaseModel):

    name: str = Field(min_length=1)

    category: str = Field(min_length=1)

    language: str = Field(min_length=1)

    confidence: ConfidenceLevel

    confidence_score: int = Field(ge=1, le=100)

    evidence: list[FrameworkEvidence] = Field(
        min_length=1
    )


class FrameworkAnalysisResult(AnalyzerResult):

    frameworks: list[FrameworkDetection] = Field(
        default_factory=list
    )

    total_frameworks: int = Field(ge=0)

    analyzed_content_files: int = Field(ge=0)

    missing_content_files: int = Field(ge=0)

    tree_truncated: bool = False