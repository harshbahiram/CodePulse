from datetime import datetime

from pydantic import BaseModel, Field

from app.core.architecture_policy import DEFAULT_LAYER_POLICY_ENABLED
from app.schemas.architecture import (
    ArchitectureFinding, CircularDependencyResult, LayerDependencyViolationResult,
    LayerDiscoveryResult, ModuleMetricsResult,
)
from app.schemas.dependency_graph import DependencyEdge
from app.schemas.intelligence import AnalysisStatus, AnalysisWarning
from app.schemas.intelligence_report import ContentRetrievalStatistics
from app.schemas.performance import PerformanceAnalysisResult
from app.schemas.repository import RepositoryRequest, RepositorySnapshot
from app.schemas.static_assessment import StaticAssessment


class ArchitectureRequest(RepositoryRequest):
    layer_policy_enabled: bool = Field(default=DEFAULT_LAYER_POLICY_ENABLED,
                                      description="Evaluate the project's layered dependency policy")


class StaticReport(BaseModel):
    report_version: str = "1.0.0"
    generated_at: datetime
    snapshot: RepositorySnapshot
    content_retrieval: ContentRetrievalStatistics
    tree_truncated: bool
    duration_ms: float = Field(ge=0)
    status: AnalysisStatus
    assessment: StaticAssessment
    warnings: list[AnalysisWarning]


class RepositoryArchitectureReport(StaticReport):
    layers: LayerDiscoveryResult | None
    violations: LayerDependencyViolationResult | None
    modules: ModuleMetricsResult | None
    cycles: CircularDependencyResult | None
    edges: list[DependencyEdge]
    findings: list[ArchitectureFinding]


class RepositoryPerformanceReport(StaticReport):
    analysis: PerformanceAnalysisResult | None
