from enum import Enum

from pydantic import BaseModel, Field, model_validator

from app.schemas.finding import (
    Finding,
    FindingCategory,
    FindingConfidence,
    SeverityStatistics,
)

from app.schemas.intelligence import AnalyzerResult

from pydantic import BaseModel, Field, model_validator


class ApplicationLayer(str, Enum):
    PRESENTATION = "presentation"
    APPLICATION = "application"
    DOMAIN = "domain"
    DATA_ACCESS = "data_access"
    INFRASTRUCTURE = "infrastructure"
    CONFIGURATION = "configuration"
    SHARED = "shared"
    TEST = "test"
    UNKNOWN = "unknown"


class LayerDetectionEvidence(BaseModel):
    strategy: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=500)


class ModuleLayerClassification(BaseModel):
    module_name: str = Field(min_length=1)
    file_path: str = Field(min_length=1)

    layer: ApplicationLayer = ApplicationLayer.UNKNOWN

    confidence: FindingConfidence = FindingConfidence.LOW

    evidence: list[LayerDetectionEvidence] = Field(
        default_factory=list
    )


class ModuleArchitectureMetrics(BaseModel):
    module_name: str = Field(min_length=1)
    file_path: str = Field(min_length=1)

    layer: ApplicationLayer = ApplicationLayer.UNKNOWN

    total_lines: int = Field(default=0, ge=0)
    total_functions: int = Field(default=0, ge=0)
    total_classes: int = Field(default=0, ge=0)

    afferent_coupling: int = Field(default=0, ge=0)
    efferent_coupling: int = Field(default=0, ge=0)

    instability: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )

    cohesion: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )

    @model_validator(mode="after")
    def calculate_instability(self):
        total = (
            self.afferent_coupling
            + self.efferent_coupling
        )

        expected = (
            round(self.efferent_coupling / total, 4)
            if total
            else None
        )

        if self.instability is None:
            self.instability = expected

        elif (
            expected is None
            or abs(self.instability - expected) > 0.0001
        ):
            raise ValueError(
                "Instability does not match coupling metrics"
            )

        return self


class ArchitectureMetadata(BaseModel):
    source_layer: ApplicationLayer | None = None
    target_layer: ApplicationLayer | None = None

    source_module: str | None = None
    target_module: str | None = None

    metric_name: str | None = None

    observed_value: float | None = Field(
        default=None,
        ge=0,
        allow_inf_nan=False,
    )

    threshold_value: float | None = Field(
        default=None,
        ge=0,
        allow_inf_nan=False,
    )


class ArchitectureFinding(Finding):
    category: FindingCategory = FindingCategory.ARCHITECTURE

    architecture: ArchitectureMetadata = Field(
        default_factory=ArchitectureMetadata
    )

    @model_validator(mode="after")
    def validate_architecture_category(self):
        if self.category != FindingCategory.ARCHITECTURE:
            raise ValueError(
                "Invalid architecture finding category"
            )

        return self


class ArchitectureAnalysisStatistics(BaseModel):
    total_candidate_files: int = Field(default=0, ge=0)
    analyzed_files: int = Field(default=0, ge=0)
    skipped_files: int = Field(default=0, ge=0)
    failed_files: int = Field(default=0, ge=0)

    total_modules: int = Field(default=0, ge=0)
    classified_modules: int = Field(default=0, ge=0)

    total_findings: int = Field(default=0, ge=0)
    affected_files: int = Field(default=0, ge=0)

    severity_counts: SeverityStatistics = Field(
        default_factory=SeverityStatistics
    )

    @model_validator(mode="after")
    def validate_statistics(self):
        if self.total_candidate_files != (
            self.analyzed_files
            + self.skipped_files
            + self.failed_files
        ):
            raise ValueError(
                "Invalid architecture file statistics"
            )

        if self.classified_modules > self.total_modules:
            raise ValueError(
                "Invalid classified module count"
            )

        if self.total_findings != self.severity_counts.total:
            raise ValueError(
                "Invalid architecture severity count"
            )

        if self.affected_files > self.analyzed_files:
            raise ValueError(
                "Invalid affected file count"
            )

        return self


class ArchitectureAnalysisResult(AnalyzerResult):
    findings: list[ArchitectureFinding] = Field(
        default_factory=list
    )

    module_metrics: list[ModuleArchitectureMetrics] = Field(
        default_factory=list
    )

    layer_classifications: list[
        ModuleLayerClassification
    ] = Field(default_factory=list)

    statistics: ArchitectureAnalysisStatistics = Field(
        default_factory=ArchitectureAnalysisStatistics
    )

    tree_truncated: bool = False
    findings_truncated: bool = False
    analysis_limit_reached: bool = False

    duration_ms: float = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_result(self):
        if len(self.findings) != self.statistics.total_findings:
            raise ValueError(
                "Invalid architecture finding count"
            )

        return self

class LayerDiscoveryStatistics(BaseModel):
    total_candidate_files: int = Field(default=0, ge=0)
    analyzed_files: int = Field(default=0, ge=0)
    skipped_files: int = Field(default=0, ge=0)
    failed_files: int = Field(default=0, ge=0)

    classified_modules: int = Field(default=0, ge=0)
    unknown_modules: int = Field(default=0, ge=0)

    high_confidence_modules: int = Field(default=0, ge=0)
    medium_confidence_modules: int = Field(default=0, ge=0)
    low_confidence_modules: int = Field(default=0, ge=0)

    layer_distribution: dict[ApplicationLayer, int] = Field(
        default_factory=dict
    )

    @model_validator(mode="after")
    def validate_statistics(self):
        if self.total_candidate_files != (
            self.analyzed_files
            + self.skipped_files
            + self.failed_files
        ):
            raise ValueError("Invalid file statistics")

        if self.analyzed_files != (
            self.classified_modules + self.unknown_modules
        ):
            raise ValueError("Invalid classification statistics")

        if self.analyzed_files != (
            self.high_confidence_modules
            + self.medium_confidence_modules
            + self.low_confidence_modules
        ):
            raise ValueError("Invalid confidence statistics")

        if any(count < 0 for count in self.layer_distribution.values()):
            raise ValueError("Invalid layer distribution")

        if sum(self.layer_distribution.values()) != self.analyzed_files:
            raise ValueError("Layer distribution count mismatch")

        if self.layer_distribution.get(
            ApplicationLayer.UNKNOWN, 0
        ) != self.unknown_modules:
            raise ValueError("Unknown module count mismatch")

        return self


class LayerDiscoveryResult(AnalyzerResult):
    classifications: list[ModuleLayerClassification] = Field(
        default_factory=list
    )

    statistics: LayerDiscoveryStatistics = Field(
        default_factory=LayerDiscoveryStatistics
    )

    tree_truncated: bool = False
    analysis_limit_reached: bool = False
    duration_ms: float = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_result(self):
        if len(self.classifications) != self.statistics.analyzed_files:
            raise ValueError("Invalid classification count")

        paths = [
            item.file_path for item in self.classifications
        ]

        if len(paths) != len(set(paths)):
            raise ValueError("Duplicate module classifications")

        return self

class InternalDependencyEdge(BaseModel):
    source_path: str = Field(min_length=1)
    target_path: str = Field(min_length=1)

    import_line: int = Field(default=1, ge=1)


class LayerDependencyStatistics(BaseModel):
    total_dependencies: int = Field(default=0, ge=0)
    evaluated_dependencies: int = Field(default=0, ge=0)
    skipped_dependencies: int = Field(default=0, ge=0)

    permitted_dependencies: int = Field(default=0, ge=0)
    violating_dependencies: int = Field(default=0, ge=0)

    total_findings: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_statistics(self):
        if self.total_dependencies != (
            self.evaluated_dependencies
            + self.skipped_dependencies
        ):
            raise ValueError("Invalid dependency statistics")

        if self.evaluated_dependencies != (
            self.permitted_dependencies
            + self.violating_dependencies
        ):
            raise ValueError("Invalid evaluation statistics")

        if self.total_findings > self.violating_dependencies:
            raise ValueError("Invalid violation finding count")

        return self


class LayerDependencyViolationResult(AnalyzerResult):
    policy_enabled: bool = False

    findings: list[ArchitectureFinding] = Field(
        default_factory=list
    )

    statistics: LayerDependencyStatistics = Field(
        default_factory=LayerDependencyStatistics
    )

    dependency_graph_incomplete: bool = False
    analysis_limit_reached: bool = False
    findings_truncated: bool = False

    duration_ms: float = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_result(self):
        if len(self.findings) != self.statistics.total_findings:
            raise ValueError("Invalid finding count")

        if not self.policy_enabled and self.findings:
            raise ValueError(
                "Disabled policy cannot generate findings"
            )

        return self

class InternalDependencyEdge(BaseModel):
    source_path: str = Field(min_length=1)
    target_path: str = Field(min_length=1)

    import_line: int = Field(default=1, ge=1)


class LayerDependencyStatistics(BaseModel):
    total_dependencies: int = Field(default=0, ge=0)
    evaluated_dependencies: int = Field(default=0, ge=0)
    skipped_dependencies: int = Field(default=0, ge=0)

    permitted_dependencies: int = Field(default=0, ge=0)
    violating_dependencies: int = Field(default=0, ge=0)

    total_findings: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_statistics(self):
        if self.total_dependencies != (
            self.evaluated_dependencies
            + self.skipped_dependencies
        ):
            raise ValueError("Invalid dependency statistics")

        if self.evaluated_dependencies != (
            self.permitted_dependencies
            + self.violating_dependencies
        ):
            raise ValueError("Invalid evaluation statistics")

        if self.total_findings > self.violating_dependencies:
            raise ValueError("Invalid violation finding count")

        return self


class LayerDependencyViolationResult(AnalyzerResult):
    policy_enabled: bool = False

    findings: list[ArchitectureFinding] = Field(
        default_factory=list
    )

    statistics: LayerDependencyStatistics = Field(
        default_factory=LayerDependencyStatistics
    )

    dependency_graph_incomplete: bool = False
    analysis_limit_reached: bool = False
    findings_truncated: bool = False

    duration_ms: float = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_result(self):
        if len(self.findings) != self.statistics.total_findings:
            raise ValueError("Invalid finding count")

        if not self.policy_enabled and self.findings:
            raise ValueError(
                "Disabled policy cannot generate findings"
            )

        return self

class ModuleCouplingMetrics(BaseModel):
    file_path: str = Field(min_length=1)

    afferent_coupling: int = Field(default=0, ge=0)
    efferent_coupling: int = Field(default=0, ge=0)

    instability: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )

    incoming_modules: list[str] = Field(
        default_factory=list
    )

    outgoing_modules: list[str] = Field(
        default_factory=list
    )

    @model_validator(mode="after")
    def validate_coupling(self):
        if self.afferent_coupling != len(
            set(self.incoming_modules)
        ):
            raise ValueError("Invalid incoming coupling")

        if self.efferent_coupling != len(
            set(self.outgoing_modules)
        ):
            raise ValueError("Invalid outgoing coupling")

        if len(self.incoming_modules) != len(
            set(self.incoming_modules)
        ):
            raise ValueError("Duplicate incoming modules")

        if len(self.outgoing_modules) != len(
            set(self.outgoing_modules)
        ):
            raise ValueError("Duplicate outgoing modules")

        if (
            self.file_path in self.incoming_modules
            or self.file_path in self.outgoing_modules
        ):
            raise ValueError("Self dependency is not allowed")

        total = (
            self.afferent_coupling
            + self.efferent_coupling
        )

        expected = (
            round(self.efferent_coupling / total, 4)
            if total
            else None
        )

        if self.instability != expected:
            raise ValueError("Invalid instability value")

        return self


class ModuleCohesionMetrics(BaseModel):
    function_count: int = Field(default=0, ge=0)

    analyzed_functions: int = Field(default=0, ge=0)

    total_function_pairs: int = Field(default=0, ge=0)
    related_function_pairs: int = Field(default=0, ge=0)

    cohesion: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )

    analysis_limit_reached: bool = False

    @model_validator(mode="after")
    def validate_cohesion(self):
        if self.analyzed_functions > self.function_count:
            raise ValueError("Invalid analyzed function count")

        expected_pairs = (
            self.analyzed_functions
            * (self.analyzed_functions - 1)
            // 2
        )

        if self.total_function_pairs != expected_pairs:
            raise ValueError("Invalid function pair count")

        if self.related_function_pairs > self.total_function_pairs:
            raise ValueError("Invalid related function count")

        expected = (
            round(
                self.related_function_pairs
                / self.total_function_pairs,
                4,
            )
            if self.total_function_pairs
            else None
        )

        if self.cohesion != expected:
            raise ValueError("Invalid cohesion value")

        return self


class ModuleMetricsDetail(BaseModel):
    file_path: str = Field(min_length=1)

    total_lines: int = Field(default=0, ge=0)
    function_count: int = Field(default=0, ge=0)
    class_count: int = Field(default=0, ge=0)

    coupling: ModuleCouplingMetrics
    cohesion: ModuleCohesionMetrics

    god_module_signals: list[str] = Field(
        default_factory=list
    )

    @model_validator(mode="after")
    def validate_module_metrics(self):
        if self.file_path != self.coupling.file_path:
            raise ValueError("Module path mismatch")

        return self


class ModuleMetricsStatistics(BaseModel):
    total_candidate_files: int = Field(default=0, ge=0)
    analyzed_files: int = Field(default=0, ge=0)
    skipped_files: int = Field(default=0, ge=0)
    failed_files: int = Field(default=0, ge=0)

    high_incoming_modules: int = Field(default=0, ge=0)
    high_outgoing_modules: int = Field(default=0, ge=0)
    low_cohesion_modules: int = Field(default=0, ge=0)
    god_modules: int = Field(default=0, ge=0)

    total_findings: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_statistics(self):
        if self.total_candidate_files != (
            self.analyzed_files
            + self.skipped_files
            + self.failed_files
        ):
            raise ValueError("Invalid module statistics")

        counts = (
            self.high_incoming_modules,
            self.high_outgoing_modules,
            self.low_cohesion_modules,
            self.god_modules,
        )

        if any(count > self.analyzed_files for count in counts):
            raise ValueError("Invalid metric counts")

        if self.total_findings > sum(counts):
            raise ValueError("Invalid finding count")

        return self


class ModuleMetricsResult(AnalyzerResult):
    modules: list[ModuleMetricsDetail] = Field(
        default_factory=list
    )

    findings: list[ArchitectureFinding] = Field(
        default_factory=list
    )

    statistics: ModuleMetricsStatistics = Field(
        default_factory=ModuleMetricsStatistics
    )

    tree_truncated: bool = False
    dependency_graph_incomplete: bool = False
    analysis_limit_reached: bool = False
    findings_truncated: bool = False

    duration_ms: float = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_result(self):
        if len(self.modules) != self.statistics.analyzed_files:
            raise ValueError("Invalid module count")

        if len(self.findings) != self.statistics.total_findings:
            raise ValueError("Invalid finding count")

        paths = [module.file_path for module in self.modules]

        if len(paths) != len(set(paths)):
            raise ValueError("Duplicate module metrics")

        return self

class CircularDependencyType(str, Enum):
    DIRECT = "direct"
    MULTI_MODULE = "multi_module"


class CircularDependencyComponent(BaseModel):
    component_id: str = Field(min_length=1)

    cycle_type: CircularDependencyType

    modules: list[str] = Field(
        min_length=2
    )

    internal_edge_count: int = Field(ge=2)

    evidence_edges: list[InternalDependencyEdge] = Field(
        default_factory=list
    )

    evidence_truncated: bool = False

    @property
    def module_count(self) -> int:
        return len(self.modules)

    @model_validator(mode="after")
    def validate_component(self):
        module_set = set(self.modules)

        if len(module_set) != len(self.modules):
            raise ValueError("Duplicate component modules")

        expected_type = (
            CircularDependencyType.DIRECT
            if len(self.modules) == 2
            else CircularDependencyType.MULTI_MODULE
        )

        if self.cycle_type != expected_type:
            raise ValueError("Invalid circular dependency type")

        if self.internal_edge_count < len(self.modules):
            raise ValueError("Invalid internal edge count")

        if len(self.evidence_edges) > self.internal_edge_count:
            raise ValueError("Invalid evidence edge count")

        if self.evidence_truncated != (
            len(self.evidence_edges) < self.internal_edge_count
        ):
            raise ValueError("Invalid evidence truncation status")

        seen = set()

        for edge in self.evidence_edges:
            if (
                edge.source_path not in module_set
                or edge.target_path not in module_set
            ):
                raise ValueError(
                    "Evidence edge is outside the component"
                )

            if edge.source_path == edge.target_path:
                raise ValueError("Unexpected self dependency")

            key = (
                edge.source_path,
                edge.target_path,
            )

            if key in seen:
                raise ValueError("Duplicate evidence edge")

            seen.add(key)

        return self


class CircularDependencyStatistics(BaseModel):
    total_modules: int = Field(default=0, ge=0)
    analyzed_modules: int = Field(default=0, ge=0)
    skipped_modules: int = Field(default=0, ge=0)

    total_dependencies: int = Field(default=0, ge=0)
    analyzed_dependencies: int = Field(default=0, ge=0)
    skipped_dependencies: int = Field(default=0, ge=0)

    total_components: int = Field(default=0, ge=0)

    direct_cycles: int = Field(default=0, ge=0)
    multi_module_cycles: int = Field(default=0, ge=0)

    affected_modules: int = Field(default=0, ge=0)
    largest_component_size: int = Field(default=0, ge=0)

    total_findings: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_statistics(self):
        if self.total_modules != (
            self.analyzed_modules + self.skipped_modules
        ):
            raise ValueError("Invalid module statistics")

        if self.total_dependencies != (
            self.analyzed_dependencies
            + self.skipped_dependencies
        ):
            raise ValueError("Invalid dependency statistics")

        if self.total_components != (
            self.direct_cycles + self.multi_module_cycles
        ):
            raise ValueError("Invalid component statistics")

        if self.affected_modules > self.analyzed_modules:
            raise ValueError("Invalid affected module count")

        if self.largest_component_size > self.affected_modules:
            raise ValueError("Invalid largest component size")

        if self.total_findings > self.total_components:
            raise ValueError("Invalid finding count")

        if self.total_components == 0 and (
            self.affected_modules
            or self.largest_component_size
        ):
            raise ValueError("Unexpected component statistics")

        return self


class CircularDependencyResult(AnalyzerResult):
    components: list[CircularDependencyComponent] = Field(
        default_factory=list
    )

    findings: list[ArchitectureFinding] = Field(
        default_factory=list
    )

    statistics: CircularDependencyStatistics = Field(
        default_factory=CircularDependencyStatistics
    )

    dependency_graph_incomplete: bool = False
    analysis_limit_reached: bool = False
    findings_truncated: bool = False

    duration_ms: float = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_result(self):
        if len(self.components) != self.statistics.total_components:
            raise ValueError("Invalid component count")

        if len(self.findings) != self.statistics.total_findings:
            raise ValueError("Invalid finding count")

        affected = set()

        for component in self.components:
            modules = set(component.modules)

            if affected & modules:
                raise ValueError(
                    "Strongly connected components cannot overlap"
                )

            affected.update(modules)

        if len(affected) != self.statistics.affected_modules:
            raise ValueError("Invalid affected module count")

        return self
