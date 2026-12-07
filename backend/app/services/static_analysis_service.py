from datetime import datetime, timezone
from time import perf_counter

from app.analyzers.architecture.circular_dependency_analyzer import CircularDependencyAnalyzer
from app.analyzers.architecture.dependency_violation_analyzer import ArchitecturalDependencyViolationAnalyzer
from app.analyzers.architecture.layer_analyzer import ApplicationLayerAnalyzer
from app.analyzers.architecture.module_metrics_analyzer import ModuleMetricsAnalyzer
from app.analyzers.dependency_graph_analyzer import DependencyGraphAnalyzer
from app.analyzers.performance.performance_analyzer import PerformanceAnalyzer
from app.analyzers.python_ast_analyzer import PythonASTAnalyzer
from app.analyzers.python_symbol_analyzer import PythonSymbolAnalyzer
from app.core.architecture_policy import DEFAULT_LAYER_POLICY_ENABLED
from app.metrics.static_scoring import score_architecture, score_performance
from app.schemas.architecture import InternalDependencyEdge
from app.schemas.intelligence import AnalysisStatus, AnalysisWarning
from app.schemas.repository_file import FileSkipReason
from app.schemas.static_report import RepositoryArchitectureReport, RepositoryPerformanceReport
from app.services.repository_context_service import ContextBuildResult, RepositoryContextService


def coverage_reasons(build):
    reasons = set()
    stats = build.statistics
    if build.context.tree.truncated:
        reasons.add("TREE_TRUNCATED")
    if (stats.limit_reached or stats.failed_files or stats.skipped_files
            or stats.downloaded_files < stats.eligible_files):
        reasons.add("CONTENT_RETRIEVAL_INCOMPLETE")
    limits = {FileSkipReason.FILE_TOO_LARGE, FileSkipReason.FILE_COUNT_LIMIT,
              FileSkipReason.TOTAL_SIZE_LIMIT}
    if any(f.reason in limits and f.path.lower().endswith((".py", ".pyi"))
           for f in build.context.filtered_files.skipped_files):
        reasons.add("PYTHON_FILES_EXCLUDED_BY_LIMIT")
    return reasons


class StaticAnalysisSession:
    """One snapshot and one parse shared by all requested static analyses."""

    def __init__(self, build: ContextBuildResult):
        self.build = build
        self.base_reasons = coverage_reasons(build)
        self.base_warnings = list(build.warnings)
        self.ast_report = None
        self.files = {}
        try:
            self.ast_report, self.files = PythonASTAnalyzer().analyze_with_trees(build.context)
        except Exception:
            self.base_reasons.add("AST_FAILED")
            self.base_warnings.append(AnalysisWarning(code="AST_FAILED", message="Python parsing failed"))
        if self.ast_report and self.ast_report.status != AnalysisStatus.SUCCESS:
            self.base_reasons.add("AST_INCOMPLETE")

    def _header(self, started, assessment, warnings, attempted_failure):
        status = AnalysisStatus.SUCCESS
        if not assessment.analyzed_files:
            status = AnalysisStatus.FAILED if attempted_failure else AnalysisStatus.SKIPPED
        elif assessment.coverage_reasons:
            status = AnalysisStatus.PARTIAL
        return dict(generated_at=datetime.now(timezone.utc),
                    duration_ms=round((perf_counter() - started) * 1000, 2),
                    status=status, snapshot=self.build.context.snapshot,
                    content_retrieval=self.build.statistics,
                    tree_truncated=self.build.context.tree.truncated, assessment=assessment,
                    warnings=warnings[:200])

    @staticmethod
    def _run(name, reasons, warnings, operation):
        try:
            result = operation()
        except Exception:
            reasons.add(f"{name}_FAILED")
            warnings.append(AnalysisWarning(code=f"{name}_FAILED", message=f"{name} analysis failed"))
            return None
        if result.status != AnalysisStatus.SUCCESS:
            reasons.add(f"{name}_{result.status.value.upper()}")
        warnings.extend(result.warnings[:max(0, 200 - len(warnings))])
        return result

    def performance(self, started=None):
        started = perf_counter() if started is None else started
        reasons, warnings = self.base_reasons.copy(), self.base_warnings.copy()
        result = None
        if self.ast_report is not None:
            result = self._run("PERFORMANCE", reasons, warnings,
                               lambda: PerformanceAnalyzer().analyze_parsed(self.ast_report, self.files))
        assessment = score_performance(result.findings if result else [],
                                       result.statistics.analyzed_files if result else 0, reasons)
        failed = result is None or result.status == AnalysisStatus.FAILED
        return RepositoryPerformanceReport(**self._header(started, assessment, warnings, failed),
                                           analysis=result)

    def architecture(self, layer_policy_enabled=DEFAULT_LAYER_POLICY_ENABLED, started=None):
        started = perf_counter() if started is None else started
        reasons, warnings = self.base_reasons.copy(), self.base_warnings.copy()
        layers = graph = modules = violations = cycles = None
        if self.ast_report is not None:
            parsed = self.ast_report, self.files
            layers = self._run("LAYERS", reasons, warnings,
                               lambda: ApplicationLayerAnalyzer().analyze_parsed(*parsed))
            symbols = self._run("SYMBOLS", reasons, warnings,
                                lambda: PythonSymbolAnalyzer().analyze_parsed(*parsed))
            if symbols is not None:
                graph = self._run("GRAPH", reasons, warnings, lambda: DependencyGraphAnalyzer()
                                  .analyze_symbols(self.build.context, symbols))
            edges = [InternalDependencyEdge(source_path=e.source_path, target_path=e.target_path,
                                            import_line=min(e.line_numbers, default=1))
                     for e in graph.edges] if graph else []
            incomplete = graph is None or graph.status != AnalysisStatus.SUCCESS or bool(self.base_reasons)
            modules = self._run("MODULES", reasons, warnings, lambda: ModuleMetricsAnalyzer()
                                .analyze_parsed(*parsed, edges, dependency_graph_incomplete=incomplete))
            if graph:
                cycles = self._run("CYCLES", reasons, warnings, lambda: CircularDependencyAnalyzer()
                                   .analyze([n.path for n in graph.nodes if n.analyzed], edges,
                                            dependency_graph_incomplete=incomplete))
                if layers:
                    violations = self._run("LAYER_POLICY", reasons, warnings,
                                           lambda: ArchitecturalDependencyViolationAnalyzer(layer_policy_enabled)
                                           .analyze(layers, edges, dependency_graph_incomplete=incomplete))
        unique = {f.fingerprint: f for component in (modules, violations, cycles) if component
                  for f in component.findings}
        findings = sorted(unique.values(), key=lambda f: (f.location.file_path, f.location.start_line,
                                                          f.rule_id, f.fingerprint))
        analyzed = max((c.statistics.analyzed_files for c in (modules, layers) if c), default=0)
        assessment = score_architecture(findings, analyzed, reasons)
        failed = self.ast_report is None or bool(self.ast_report.statistics.failed_files) or any(
            reason.endswith("_FAILED") for reason in reasons)
        return RepositoryArchitectureReport(**self._header(started, assessment, warnings, failed),
                                            findings=findings, layers=layers, modules=modules,
                                            violations=violations, cycles=cycles,
                                            edges=graph.edges if graph else [])


class RepositoryStaticService:
    def __init__(self, github_client):
        self.context_service = RepositoryContextService(github_client)

    def session(self, request):
        build = self.context_service.build_context(str(request.repository_url), request.branch)
        return StaticAnalysisSession(build)
