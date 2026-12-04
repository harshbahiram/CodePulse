from time import perf_counter

from app.core.architecture_policy import (
    MAX_CIRCULAR_DEPENDENCY_MODULES,
    MAX_CIRCULAR_DEPENDENCY_EDGES,
    MAX_CIRCULAR_DEPENDENCY_FINDINGS,
)

from app.metrics.circular_dependency_analysis import (
    CircularDependencyEngine,
)

from app.metrics.layer_dependency_analysis import (
    LayerDependencyAnalyzer,
)

from app.rules.architecture.circular_dependency_rules import (
    CircularDependencyRules,
)

from app.schemas.architecture import (
    InternalDependencyEdge,
    CircularDependencyResult,
    CircularDependencyStatistics,
    CircularDependencyType,
)

from app.schemas.intelligence import (
    AnalysisStatus,
    AnalysisWarning,
)


class CircularDependencyAnalyzer:

    def __init__(self):
        self.engine = CircularDependencyEngine()
        self.rules = CircularDependencyRules()

    @property
    def name(self) -> str:
        return "circular_dependency_analyzer"

    def analyze(
        self,
        module_paths: list[str],
        dependency_edges: list[InternalDependencyEdge],
        *,
        dependency_graph_incomplete: bool = False,
    ) -> CircularDependencyResult:

        started = perf_counter()

        warnings = []

        modules = sorted(set(module_paths))

        edges = LayerDependencyAnalyzer.deduplicate_edges(
            dependency_edges
        )

        total_modules = len(modules)
        total_dependencies = len(edges)

        selected_modules = modules[
            :MAX_CIRCULAR_DEPENDENCY_MODULES
        ]

        selected_module_set = set(selected_modules)

        known_module_set = set(modules)

        missing_endpoints = any(
            edge.source_path not in known_module_set
            or edge.target_path not in known_module_set
            for edge in edges
        )

        relevant_edges = [
            edge
            for edge in edges
            if (
                edge.source_path in selected_module_set
                and edge.target_path in selected_module_set
                and edge.source_path != edge.target_path
            )
        ]

        selected_edges = relevant_edges[
            :MAX_CIRCULAR_DEPENDENCY_EDGES
        ]

        limit_reached = (
            total_modules > MAX_CIRCULAR_DEPENDENCY_MODULES
            or len(relevant_edges)
            > MAX_CIRCULAR_DEPENDENCY_EDGES
        )

        graph_incomplete = (
            dependency_graph_incomplete
            or missing_endpoints
            or limit_reached
        )

        if graph_incomplete:
            warnings.append(
                AnalysisWarning(
                    code="CIRCULAR_GRAPH_INCOMPLETE",
                    message=(
                        "Dependency graph coverage is incomplete. "
                        "Additional circular dependencies may exist."
                    ),
                )
            )

        if limit_reached:
            warnings.append(
                AnalysisWarning(
                    code="CIRCULAR_ANALYSIS_LIMIT",
                    message=(
                        "Circular dependency analysis reached "
                        "configured resource limits."
                    ),
                )
            )

        components = self.engine.analyze(
            selected_modules,
            selected_edges,
        )

        findings = [
            self.rules.create_finding(component)
            for component in components
        ]

        severity_order = {
            "critical": 0,
            "high": 1,
            "medium": 2,
            "low": 3,
            "info": 4,
        }

        findings.sort(
            key=lambda finding: (
                severity_order[finding.severity.value],
                finding.location.file_path,
                finding.location.start_line,
                finding.fingerprint,
            )
        )

        findings_truncated = (
            len(findings) > MAX_CIRCULAR_DEPENDENCY_FINDINGS
        )

        findings = findings[
            :MAX_CIRCULAR_DEPENDENCY_FINDINGS
        ]

        if findings_truncated:
            warnings.append(
                AnalysisWarning(
                    code="CIRCULAR_FINDINGS_TRUNCATED",
                    message=(
                        "Circular dependency finding limit reached."
                    ),
                )
            )

        if any(
            component.evidence_truncated
            for component in components
        ):
            warnings.append(
                AnalysisWarning(
                    code="CIRCULAR_EVIDENCE_TRUNCATED",
                    message=(
                        "Some component evidence edges were "
                        "omitted from the report."
                    ),
                )
            )

        direct_cycles = sum(
            component.cycle_type
            == CircularDependencyType.DIRECT
            for component in components
        )

        multi_module_cycles = sum(
            component.cycle_type
            == CircularDependencyType.MULTI_MODULE
            for component in components
        )

        affected_modules = {
            module
            for component in components
            for module in component.modules
        }

        statistics = CircularDependencyStatistics(
            total_modules=total_modules,

            analyzed_modules=len(selected_modules),

            skipped_modules=(
                total_modules - len(selected_modules)
            ),

            total_dependencies=total_dependencies,

            analyzed_dependencies=len(selected_edges),

            skipped_dependencies=(
                total_dependencies - len(selected_edges)
            ),

            total_components=len(components),

            direct_cycles=direct_cycles,
            multi_module_cycles=multi_module_cycles,

            affected_modules=len(affected_modules),

            largest_component_size=max(
                (
                    component.module_count
                    for component in components
                ),
                default=0,
            ),

            total_findings=len(findings),
        )

        if not selected_modules:
            status = AnalysisStatus.SKIPPED

        elif graph_incomplete or findings_truncated:
            status = AnalysisStatus.PARTIAL

        else:
            status = AnalysisStatus.SUCCESS

        return CircularDependencyResult(
            analyzer_name=self.name,
            status=status,

            components=components,
            findings=findings,
            statistics=statistics,
            warnings=warnings,

            dependency_graph_incomplete=graph_incomplete,
            analysis_limit_reached=limit_reached,
            findings_truncated=findings_truncated,

            duration_ms=round(
                (perf_counter() - started) * 1000,
                2,
            ),
        )