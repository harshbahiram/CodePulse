from enum import Enum

from pydantic import BaseModel, Field


class QualityGrade(str, Enum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"
    E = "E"


class QualityScoreStatus(str, Enum):
    COMPLETE = "complete"
    PROVISIONAL = "provisional"
    UNAVAILABLE = "unavailable"


class RepositoryQualityMetrics(BaseModel):

    total_files: int = Field(default=0, ge=0)

    total_lines: int = Field(default=0, ge=0)

    non_empty_lines: int = Field(default=0, ge=0)

    blank_lines: int = Field(default=0, ge=0)

    total_functions: int = Field(default=0, ge=0)

    total_classes: int = Field(default=0, ge=0)

    async_functions: int = Field(default=0, ge=0)

    average_cyclomatic_complexity: float = Field(
        default=0, ge=0
    )

    max_cyclomatic_complexity: int = Field(
        default=0, ge=0
    )

    average_cognitive_complexity: float = Field(
        default=0, ge=0
    )

    max_cognitive_complexity: int = Field(
        default=0, ge=0
    )

    average_function_lines: float = Field(
        default=0, ge=0
    )

    max_function_lines: int = Field(
        default=0, ge=0
    )

    average_function_parameters: float = Field(
        default=0, ge=0
    )

    max_function_parameters: int = Field(
        default=0, ge=0
    )

    average_nesting_depth: float = Field(
        default=0, ge=0
    )

    max_nesting_depth: int = Field(
        default=0, ge=0
    )

    total_return_statements: int = Field(
        default=0, ge=0
    )

    duplicate_groups: int = Field(default=0, ge=0)

    duplicated_lines: int = Field(default=0, ge=0)

    duplication_percentage: float = Field(
        default=0, ge=0, le=100
    )

    duplication_truncated: bool = False


class QualityDimensionScores(BaseModel):

    complexity: float = Field(ge=0, le=100)

    maintainability: float = Field(ge=0, le=100)

    duplication: float = Field(ge=0, le=100)

    code_hygiene: float = Field(ge=0, le=100)

    error_handling: float = Field(ge=0, le=100)


class QualityAssessment(BaseModel):

    scoring_version: str = "1.0.0"

    status: QualityScoreStatus

    score: float | None = Field(
        default=None, ge=0, le=100
    )

    grade: QualityGrade | None = None

    dimensions: QualityDimensionScores | None = None

    weighted_findings: float = Field(
        default=0, ge=0
    )

    findings_per_kloc: float = Field(
        default=0, ge=0
    )

    analysis_coverage: float = Field(
        default=0, ge=0, le=100
    )

    reasons: list[str] = Field(
        default_factory=list
    )