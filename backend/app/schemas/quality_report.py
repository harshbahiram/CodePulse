from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.repository import (
    RepositoryRequest,
    RepositorySnapshot
)

from app.schemas.repository_tree import (
    RepositoryTreeStatistics
)

from app.schemas.intelligence import (
    AnalysisStatus,
    AnalysisWarning
)

from app.schemas.intelligence_report import (
    ContentRetrievalStatistics
)

from app.schemas.code_quality import (
    CodeQualityAnalysisResult
)


class RepositoryQualityRequest(RepositoryRequest):
    """Request for repository code quality analysis."""

    pass


class RepositoryQualityReport(BaseModel):

    report_version: str = "1.0.0"

    generated_at: datetime

    duration_ms: float = Field(ge=0)

    status: AnalysisStatus

    snapshot: RepositorySnapshot

    tree_statistics: RepositoryTreeStatistics

    tree_truncated: bool = False

    content_retrieval: ContentRetrievalStatistics

    analysis: CodeQualityAnalysisResult

    warnings: list[AnalysisWarning] = Field(
        default_factory=list
    )