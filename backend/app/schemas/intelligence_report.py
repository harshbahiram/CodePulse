from datetime import datetime

from pydantic import (
    BaseModel,
    Field,
    SerializeAsAny
)

from app.schemas.repository import (
    RepositorySnapshot,
    RepositoryLanguages
)

from app.schemas.intelligence import (
    AnalyzerResult,
    AnalysisStatus,
    AnalysisWarning
)

from app.schemas.repository_tree import (
    RepositoryTreeStatistics
)


class ContentRetrievalStatistics(BaseModel):

    eligible_files: int = Field(ge=0)

    attempted_files: int = Field(ge=0)

    downloaded_files: int = Field(ge=0)

    failed_files: int = Field(ge=0)

    skipped_files: int = Field(ge=0)

    downloaded_bytes: int = Field(ge=0)

    limit_reached: bool = False


class IntelligenceSummary(BaseModel):

    total_analyzers: int = Field(ge=0)

    successful_analyzers: int = Field(ge=0)

    partial_analyzers: int = Field(ge=0)

    failed_analyzers: int = Field(ge=0)

    skipped_analyzers: int = Field(ge=0)

    total_warnings: int = Field(ge=0)


class IntelligenceAnalyzerReports(BaseModel):

    language: SerializeAsAny[AnalyzerResult]

    framework: SerializeAsAny[AnalyzerResult]

    dependency: SerializeAsAny[AnalyzerResult]

    structure: SerializeAsAny[AnalyzerResult]

    entry_point: SerializeAsAny[AnalyzerResult]

    python_ast: SerializeAsAny[AnalyzerResult]

    python_symbols: SerializeAsAny[AnalyzerResult]

    dependency_graph: SerializeAsAny[AnalyzerResult]


class RepositoryIntelligenceReport(BaseModel):

    report_version: str

    generated_at: datetime

    duration_ms: float = Field(ge=0)

    status: AnalysisStatus

    snapshot: RepositorySnapshot

    languages: RepositoryLanguages | None = None

    tree_statistics: RepositoryTreeStatistics

    tree_truncated: bool = False

    content_retrieval: ContentRetrievalStatistics

    summary: IntelligenceSummary

    analyses: IntelligenceAnalyzerReports

    warnings: list[AnalysisWarning] = Field(
        default_factory=list
    )