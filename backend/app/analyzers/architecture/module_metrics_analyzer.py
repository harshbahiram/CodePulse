import ast

from collections import Counter
from pathlib import PurePosixPath
from time import perf_counter

from app.core.architecture_policy import (
    MAX_ARCHITECTURE_ANALYZED_FILES,
    MAX_ARCHITECTURE_TOTAL_BYTES,
    MAX_ARCHITECTURE_WARNINGS,
    MAX_LAYER_DEPENDENCY_EDGES,
    MAX_MODULE_METRIC_FINDINGS,
    MODULE_METRIC_EXCLUDED_DIRECTORIES,
)

from app.metrics.coupling_analysis import CouplingAnalyzer

from app.metrics.cohesion_analysis import (
    ModuleCohesionAnalyzer,
)

from app.metrics.layer_dependency_analysis import (
    LayerDependencyAnalyzer,
)

from app.rules.architecture.module_rules import (
    ModuleArchitectureRules,
)

from app.schemas.architecture import (
    InternalDependencyEdge,
    ModuleMetricsDetail,
    ModuleMetricsStatistics,
    ModuleMetricsResult,
)

from app.schemas.intelligence import (
    AnalysisStatus,
    AnalysisWarning,
)


class ModuleMetricsAnalyzer:

    def __init__(self):
        self.coupling_analyzer = CouplingAnalyzer()
        self.cohesion_analyzer = ModuleCohesionAnalyzer()
        self.rules = ModuleArchitectureRules()

    @property
    def name(self) -> str:
        return "module_metrics_analyzer"

    @staticmethod
    def is_excluded(path: str) -> bool:
        file_path = PurePosixPath(path)

        directories = {
            part.lower()
            for part in file_path.parts[:-1]
        }

        stem = file_path.stem.lower()

        return (
            bool(
                directories
                & MODULE_METRIC_EXCLUDED_DIRECTORIES
            )
            or stem.startswith("test_")
            or stem.endswith("_test")
            or stem == "conftest"
        )

    @staticmethod
    def count_definitions(tree: ast.Module):
        function_count = 0
        class_count = 0

        for node in ast.walk(tree):
            if isinstance(
                node,
                (ast.FunctionDef, ast.AsyncFunctionDef),
            ):
                function_count += 1

            elif isinstance(node, ast.ClassDef):
                class_count += 1

        return function_count, class_count

    def analyze_parsed(
        self,
        ast_report,
        parsed_files,
        dependency_edges: list[InternalDependencyEdge],
        *,
        dependency_graph_incomplete: bool = False,
    ) -> ModuleMetricsResult:

        started = perf_counter()

        modules = []
        findings = []

        warnings = list(
            ast_report.warnings[:MAX_ARCHITECTURE_WARNINGS]
        )

        total_candidates = (
            ast_report.statistics.total_python_files
        )

        skipped = ast_report.statistics.skipped_files
        failed = ast_report.statistics.failed_files

        limit_reached = ast_report.parsing_limit_reached

        def add_warning(code, message, file_path=None):
            if len(warnings) < MAX_ARCHITECTURE_WARNINGS:
                warnings.append(
                    AnalysisWarning(
                        code=code,
                        message=message,
                        file_path=file_path,
                    )
                )

        eligible_paths = {
            path
            for path in parsed_files
            if not self.is_excluded(path)
        }

        normalized_edges = (
            LayerDependencyAnalyzer.deduplicate_edges(
                dependency_edges
            )
        )

        relevant_edges = [
            edge
            for edge in normalized_edges
            if (
                not self.is_excluded(edge.source_path)
                and not self.is_excluded(edge.target_path)
                and edge.source_path != edge.target_path
            )
        ]

        missing_endpoints = any(
            edge.source_path not in eligible_paths
            or edge.target_path not in eligible_paths
            for edge in relevant_edges
        )

        edge_limit_reached = (
            len(relevant_edges) > MAX_LAYER_DEPENDENCY_EDGES
        )

        if edge_limit_reached:
            limit_reached = True

            add_warning(
                "MODULE_DEPENDENCY_LIMIT",
                "Module dependency analysis limit reached",
            )

        graph_incomplete = (
            dependency_graph_incomplete
            or ast_report.tree_truncated
            or missing_endpoints
            or edge_limit_reached
            or ast_report.statistics.failed_files > 0
            or ast_report.statistics.skipped_files > 0
        )

        coupling_results = self.coupling_analyzer.analyze(
            sorted(eligible_paths),
            relevant_edges[:MAX_LAYER_DEPENDENCY_EDGES],
        )

        analyzed_bytes = 0
        attempted_files = 0

        for path, parsed in sorted(parsed_files.items()):

            if self.is_excluded(path):
                skipped += 1
                continue

            source_bytes = parsed.metrics.source_bytes

            if (
                attempted_files >= MAX_ARCHITECTURE_ANALYZED_FILES
                or analyzed_bytes + source_bytes
                > MAX_ARCHITECTURE_TOTAL_BYTES
            ):
                skipped += 1
                limit_reached = True
                continue

            attempted_files += 1
            analyzed_bytes += source_bytes

            try:
                function_count, class_count = (
                    self.count_definitions(parsed.tree)
                )

                cohesion = self.cohesion_analyzer.analyze(
                    parsed.tree
                )

                metrics = ModuleMetricsDetail(
                    file_path=path,
                    total_lines=parsed.metrics.total_lines,
                    function_count=function_count,
                    class_count=class_count,
                    coupling=coupling_results[path],
                    cohesion=cohesion,
                )

                metrics.god_module_signals = (
                    self.rules.get_god_module_signals(metrics)
                )

                module_findings = self.rules.evaluate(metrics)

                modules.append(metrics)
                findings.extend(module_findings)

                if cohesion.analysis_limit_reached:
                    limit_reached = True

            except Exception:
                failed += 1

                add_warning(
                    "MODULE_METRICS_FAILED",
                    "Unable to calculate module architecture metrics",
                    path,
                )

        rule_counts = Counter(
            finding.rule_id
            for finding in findings
        )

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
                finding.rule_id,
                finding.fingerprint,
            )
        )

        findings_truncated = (
            len(findings) > MAX_MODULE_METRIC_FINDINGS
        )

        findings = findings[:MAX_MODULE_METRIC_FINDINGS]

        if graph_incomplete:
            add_warning(
                "MODULE_GRAPH_INCOMPLETE",
                "Coupling metrics may underestimate dependencies",
            )

        if limit_reached:
            add_warning(
                "MODULE_METRICS_LIMIT",
                "Module metrics analysis reached resource limits",
            )

        if findings_truncated:
            add_warning(
                "MODULE_FINDINGS_TRUNCATED",
                "Module architecture finding limit reached",
            )

        statistics = ModuleMetricsStatistics(
            total_candidate_files=total_candidates,
            analyzed_files=len(modules),
            skipped_files=skipped,
            failed_files=failed,
            high_incoming_modules=rule_counts["ARCH-003"],
            high_outgoing_modules=rule_counts["ARCH-002"],
            low_cohesion_modules=rule_counts["ARCH-004"],
            god_modules=rule_counts["ARCH-005"],
            total_findings=len(findings),
        )

        error_message = None

        if not modules:

            if failed or ast_report.status == AnalysisStatus.FAILED:
                status = AnalysisStatus.FAILED
                error_message = "Module metrics analysis failed"

            else:
                status = AnalysisStatus.SKIPPED

        elif (
            skipped
            or failed
            or graph_incomplete
            or limit_reached
            or findings_truncated
            or ast_report.status != AnalysisStatus.SUCCESS
        ):
            status = AnalysisStatus.PARTIAL

        else:
            status = AnalysisStatus.SUCCESS

        return ModuleMetricsResult(
            analyzer_name=self.name,
            status=status,
            error_message=error_message,
            modules=modules,
            findings=findings,
            statistics=statistics,
            warnings=warnings,
            tree_truncated=ast_report.tree_truncated,
            dependency_graph_incomplete=graph_incomplete,
            analysis_limit_reached=limit_reached,
            findings_truncated=findings_truncated,
            duration_ms=round(
                (perf_counter() - started) * 1000,
                2,
            ),
        )
