from pydantic import BaseModel, Field

from app.schemas.intelligence import AnalyzerResult


class LanguageStatistics(BaseModel):

    language: str = Field(min_length=1)

    file_count: int = Field(ge=0)

    total_bytes: int = Field(ge=0)

    percentage: float = Field(ge=0, le=100)


class TechnologyDetection(BaseModel):

    name: str = Field(min_length=1)

    category: str = Field(min_length=1)

    evidence: list[str] = Field(min_length=1)


class LanguageAnalysisResult(AnalyzerResult):

    primary_language: str | None = None

    languages: list[LanguageStatistics] = Field(
        default_factory=list
    )

    technologies: list[TechnologyDetection] = Field(
        default_factory=list
    )

    github_languages: dict[str, int] = Field(
        default_factory=dict
    )

    total_analyzed_files: int = Field(ge=0)

    total_language_files: int = Field(ge=0)

    total_language_bytes: int = Field(ge=0)

    unclassified_files: int = Field(ge=0)

    ignored_files: int = Field(ge=0)

    tree_truncated: bool = False