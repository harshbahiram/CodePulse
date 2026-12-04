from typing import Annotated

from pydantic import BaseModel, Field

from app.schemas.quality_metrics import QualityGrade, QualityScoreStatus


Score = Annotated[float, Field(ge=0, le=100)]


class DimensionAssessment(BaseModel):
    unique_findings: int = Field(ge=0)
    penalty: float = Field(ge=0)
    score: Score | None


class StaticAssessment(BaseModel):
    scoring_version: str = "1.0.0"
    status: QualityScoreStatus
    score: Score | None
    grade: QualityGrade | None
    analyzed_files: int = Field(ge=0)
    dimensions: dict[str, DimensionAssessment]
    priority_fingerprints: list[str]
    coverage_reasons: list[str]
