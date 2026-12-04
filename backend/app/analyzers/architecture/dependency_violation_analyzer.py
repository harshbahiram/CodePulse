from time import perf_counter

from app.core.architecture_policy import (
    DEFAULT_LAYER_POLICY_ENABLED,
    MAX_LAYER_DEPENDENCY_EDGES,
    MAX_LAYER_VIOLATION_FINDINGS,
)

from app.metrics.layer_dependency_analysis import (
    LayerDependencyAnalyzer,
    DependencyEvaluationStatus,
)

from app.rules.architecture.dependency_rules import (
    LayerDependencyViolationRule,
)

from app.schemas.architecture import (
    InternalDependencyEdge,
    LayerDiscoveryResult,
    LayerDependencyStatistics,
    LayerDependencyViolationResult,
)

from app.schemas.intelligence import (
    AnalysisStatus,
    AnalysisWarning,
)


class ArchitecturalDependencyViolationAnalyzer:

    def __init__(
        self,
        policy_enabled: bool = DEFAULT_LAYER_POLICY_ENABLED,
    ):
        self.policy_enabled = policy_enabled
        self.dependency_analyzer = LayerDependencyAnalyzer()
        self.violation_rule = LayerDependencyViolationRule()

    @property
    def name(self) -> str:
        return "architectural_dependency_violation_analyzer"

    def analyze(
        self,
        layer_result: LayerDiscoveryResult,
        dependency_edges: list[InternalDependencyEdge],
        *,
        dependency_graph_incomplete: bool = False,
    ) -> LayerDependencyViolationResult:

        started = perf_counter()

        warnings = []
        findings = []

        edges = self.dependency_analyzer.deduplicate_edges(
            dependency_edges
        )

        total_dependencies = len(edges)

        graph_incomplete = (
            dependency_graph_incomplete
            or layer_result.tree_truncated
        )

        def build_result(
            status,
            statistics,
            *,
            error_message=None,
            analysis_limit_reached=False,
            findings_truncated=False,
        ):
            return LayerDependencyViolationResult(
                analyzer_name=self.name,
                status=status,
                error_message=error_message,
                policy_enabled=self.policy_enabled,
                findings=findings,
                statistics=statistics,
                warnings=warnings,
                dependency_graph_incomplete=graph_incomplete,
                analysis_limit_reached=analysis_limit_reached,
                findings_truncated=findings_truncated,
                duration_ms=round(
                    (perf_counter() - started) * 1000,
                    2,
                ),
            )

        if not self.policy_enabled:
            warnings.append(
                AnalysisWarning(
                    code="LAYER_POLICY_DISABLED",
                    message="Layer dependency policy is disabled",
                )
            )

            return build_result(
                AnalysisStatus.SKIPPED,
                LayerDependencyStatistics(
                    total_dependencies=total_dependencies,
                    skipped_dependencies=total_dependencies,
                ),
            )

        if layer_result.status == AnalysisStatus.FAILED:
            return build_result(
                AnalysisStatus.FAILED,
                LayerDependencyStatistics(
                    total_dependencies=total_dependencies,
                    skipped_dependencies=total_dependencies,
                ),
                error_message="Application layer discovery failed",
            )

        if layer_result.status == AnalysisStatus.SKIPPED:
            return build_result(
                AnalysisStatus.SKIPPED,
                LayerDependencyStatistics(
                    total_dependencies=total_dependencies,
                    skipped_dependencies=total_dependencies,
                ),
            )

        classification_index = (
            self.dependency_analyzer.build_classification_index(
                layer_result.classifications
            )
        )

        limit_reached = (
            total_dependencies > MAX_LAYER_DEPENDENCY_EDGES
        )

        selected_edges = edges[:MAX_LAYER_DEPENDENCY_EDGES]

        skipped = total_dependencies - len(selected_edges)
        permitted = 0
        violating = 0

        for edge in selected_edges:
            evaluation = self.dependency_analyzer.evaluate(
                edge,
                classification_index,
            )

            if evaluation.status == DependencyEvaluationStatus.SKIPPED:
                skipped += 1
                continue

            if evaluation.status == DependencyEvaluationStatus.PERMITTED:
                permitted += 1
                continue

            violating += 1

            finding = self.violation_rule.create_finding(
                evaluation
            )

            findings.append(finding)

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
                finding.location.symbol or "",
                finding.fingerprint,
            )
        )

        findings_truncated = (
            len(findings) > MAX_LAYER_VIOLATION_FINDINGS
        )

        findings = findings[:MAX_LAYER_VIOLATION_FINDINGS]

        if skipped:
            warnings.append(
                AnalysisWarning(
                    code="LAYER_DEPENDENCIES_SKIPPED",
                    message=(
                        "Some dependencies could not be evaluated "
                        "or were excluded by the analysis policy"
                    ),
                )
            )

        if limit_reached:
            warnings.append(
                AnalysisWarning(
                    code="LAYER_DEPENDENCY_LIMIT",
                    message="Dependency analysis limit reached",
                )
            )

        if findings_truncated:
            warnings.append(
                AnalysisWarning(
                    code="LAYER_FINDINGS_TRUNCATED",
                    message="Architecture finding limit reached",
                )
            )

        if graph_incomplete:
            warnings.append(
                AnalysisWarning(
                    code="INCOMPLETE_DEPENDENCY_GRAPH",
                    message="Dependency graph coverage is incomplete",
                )
            )

        evaluated = permitted + violating

        statistics = LayerDependencyStatistics(
            total_dependencies=total_dependencies,
            evaluated_dependencies=evaluated,
            skipped_dependencies=skipped,
            permitted_dependencies=permitted,
            violating_dependencies=violating,
            total_findings=len(findings),
        )

        if not evaluated:
            status = AnalysisStatus.SKIPPED

        elif (
            skipped
            or limit_reached
            or findings_truncated
            or graph_incomplete
            or layer_result.status != AnalysisStatus.SUCCESS
        ):
            status = AnalysisStatus.PARTIAL

        else:
            status = AnalysisStatus.SUCCESS

        return build_result(
            status,
            statistics,
            analysis_limit_reached=limit_reached,
            findings_truncated=findings_truncated,
        )