from collections import Counter
from pathlib import PurePosixPath
from time import perf_counter

from app.analyzers.python_ast_analyzer import (
    PythonASTAnalyzer,
)

from app.core.performance_policy import (
    PERFORMANCE_REPORT_VERSION,
    MAX_PERFORMANCE_ANALYZED_FILES,
    MAX_PERFORMANCE_SOURCE_BYTES,
    MAX_PERFORMANCE_TOTAL_BYTES,
    MAX_PERFORMANCE_FINDINGS,
    MAX_PERFORMANCE_WARNINGS,
    PERFORMANCE_SUPPORTED_EXTENSIONS,
    PERFORMANCE_EXCLUDED_DIRECTORIES,
)

from app.rules.engine import RuleEngine
from app.rules.registry import RuleRegistry

from app.rules.performance.default_registry import (
    create_default_performance_registry,
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus,
    AnalysisWarning,
)

from app.schemas.performance import (
    PerformanceFinding,
    PerformanceAnalysisResult,
    PerformanceAnalysisStatistics,
    PerformanceSeverityStatistics,
)


class PerformanceAnalyzer:

    def __init__(
        self,
        registry: RuleRegistry | None = None,
    ):
        self.registry = (
            registry
            if registry is not None
            else create_default_performance_registry()
        )

        self.ast_analyzer = PythonASTAnalyzer()

        self.rule_engine = RuleEngine(
            self.registry
        )

    @property
    def name(self) -> str:
        return "performance_analyzer"

    @staticmethod
    def is_excluded(path: str) -> bool:
        file_path = PurePosixPath(path)

        directories = {
            part.lower()
            for part in file_path.parts[:-1]
        }

        stem = file_path.stem.lower()

        return (
            file_path.suffix.lower()
            not in PERFORMANCE_SUPPORTED_EXTENSIONS
            or bool(
                directories
                & PERFORMANCE_EXCLUDED_DIRECTORIES
            )
            or stem.startswith("test_")
            or stem.endswith("_test")
            or stem == "conftest"
        )

    @staticmethod
    def build_statistics(
        *,
        total_candidates: int,
        analyzed_files: int,
        excluded_files: int,
        skipped_files: int,
        failed_files: int,
        findings: list[PerformanceFinding],
    ) -> PerformanceAnalysisStatistics:

        severity_counts = Counter(
            finding.severity.value
            for finding in findings
        )

        dimension_counts = Counter(
            finding.performance.dimension.value
            for finding in findings
        )

        rule_counts = Counter(
            finding.rule_id
            for finding in findings
        )

        affected_paths = {
            finding.location.file_path
            for finding in findings
        }

        return PerformanceAnalysisStatistics(
            total_candidate_files=total_candidates,
            analyzed_files=analyzed_files,
            excluded_files=excluded_files,
            skipped_files=skipped_files,
            failed_files=failed_files,

            total_findings=len(findings),
            affected_files=len(affected_paths),

            severity_counts=PerformanceSeverityStatistics(
                critical=severity_counts["critical"],
                high=severity_counts["high"],
                medium=severity_counts["medium"],
                low=severity_counts["low"],
                info=severity_counts["info"],
            ),

            dimension_counts=dict(
                sorted(dimension_counts.items())
            ),

            rule_counts=dict(
                sorted(rule_counts.items())
            ),
        )

    def analyze_parsed(
        self,
        ast_report,
        parsed_files,
    ) -> PerformanceAnalysisResult:

        started = perf_counter()

        warnings = list(
            ast_report.warnings[:MAX_PERFORMANCE_WARNINGS]
        )

        def add_warning(code, message, file_path=None):
            if len(warnings) < MAX_PERFORMANCE_WARNINGS:
                warnings.append(
                    AnalysisWarning(
                        code=code,
                        message=message,
                        file_path=file_path,
                    )
                )

        total_candidates = (
            ast_report.statistics.total_python_files
        )

        failed_files = ast_report.statistics.failed_files

        skipped_files = ast_report.statistics.skipped_files

        excluded_files = 0

        selected_files = {}

        selected_bytes = 0

        limit_reached = ast_report.parsing_limit_reached

        enabled_rules = len(
            self.registry.get_enabled_rules()
        )

        for path, parsed in sorted(parsed_files.items()):

            if self.is_excluded(path):
                excluded_files += 1
                continue

            source_bytes = parsed.metrics.source_bytes

            if (
                source_bytes > MAX_PERFORMANCE_SOURCE_BYTES
                or len(selected_files)
                >= MAX_PERFORMANCE_ANALYZED_FILES
                or selected_bytes + source_bytes
                > MAX_PERFORMANCE_TOTAL_BYTES
            ):
                skipped_files += 1
                limit_reached = True
                continue

            selected_files[path] = parsed
            selected_bytes += source_bytes

        findings = []
        analyzed_paths = set()

        findings_truncated = False
        execution_incomplete = False

        if enabled_rules == 0:

            skipped_files += len(selected_files)

            add_warning(
                "NO_PERFORMANCE_RULES",
                "No performance rules are currently enabled",
            )

        elif selected_files:

            try:
                engine_result = self.rule_engine.execute(
                    selected_files
                )

                analyzed_paths = (
                    set(engine_result.analyzed_paths)
                    & set(selected_files)
                )

                execution_incomplete = (
                    engine_result.warnings_truncated
                    or any(
                        result.status.value != "success"
                        for result in engine_result.rule_results
                    )
                )

                for warning in engine_result.warnings:
                    if len(warnings) >= MAX_PERFORMANCE_WARNINGS:
                        break

                    warnings.append(warning)

                valid_findings = {}

                for finding in engine_result.findings:

                    if (
                        not isinstance(
                            finding,
                            PerformanceFinding,
                        )
                        or finding.location.file_path
                        not in analyzed_paths
                    ):
                        execution_incomplete = True

                        add_warning(
                            "INVALID_PERFORMANCE_FINDING",
                            "An invalid performance finding was discarded",
                        )

                        continue

                    valid_findings.setdefault(
                        finding.fingerprint,
                        finding,
                    )

                findings = list(
                    valid_findings.values()
                )

                findings_truncated = (
                    engine_result.findings_truncated
                )

                failed_files += (
                    len(selected_files)
                    - len(analyzed_paths)
                )

            except Exception:
                failed_files += len(selected_files)

                analyzed_paths.clear()
                findings.clear()

                execution_incomplete = True

                add_warning(
                    "PERFORMANCE_ENGINE_FAILED",
                    "Performance rule execution failed",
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
                finding.location.start_line,
                finding.rule_id,
                finding.fingerprint,
            )
        )

        if len(findings) > MAX_PERFORMANCE_FINDINGS:
            findings_truncated = True

            findings = findings[
                :MAX_PERFORMANCE_FINDINGS
            ]

        if limit_reached:
            add_warning(
                "PERFORMANCE_ANALYSIS_LIMIT",
                "Performance analysis reached resource limits",
            )

        if findings_truncated:
            add_warning(
                "PERFORMANCE_FINDINGS_TRUNCATED",
                "Performance finding limit reached",
            )

        if execution_incomplete:
            add_warning(
                "PERFORMANCE_EXECUTION_INCOMPLETE",
                "Some performance checks did not complete",
            )

        statistics = self.build_statistics(
            total_candidates=total_candidates,
            analyzed_files=len(analyzed_paths),
            excluded_files=excluded_files,
            skipped_files=skipped_files,
            failed_files=failed_files,
            findings=findings,
        )

        error_message = None

        if not analyzed_paths:

            if failed_files:
                status = AnalysisStatus.FAILED

                error_message = (
                    "Performance analysis could not analyze files"
                )

            else:
                status = AnalysisStatus.SKIPPED

        elif (
            skipped_files
            or failed_files
            or limit_reached
            or findings_truncated
            or execution_incomplete
            or ast_report.tree_truncated
            or ast_report.status != AnalysisStatus.SUCCESS
        ):
            status = AnalysisStatus.PARTIAL

        else:
            status = AnalysisStatus.SUCCESS

        return PerformanceAnalysisResult(
            analyzer_name=self.name,
            report_version=PERFORMANCE_REPORT_VERSION,

            status=status,
            error_message=error_message,

            findings=findings,
            statistics=statistics,

            enabled_rules=enabled_rules,

            warnings=warnings,

            tree_truncated=ast_report.tree_truncated,

            analysis_limit_reached=limit_reached,

            findings_truncated=findings_truncated,

            duration_ms=round(
                (perf_counter() - started) * 1000,
                2,
            ),
        )

    def analyze(
        self,
        context: RepositoryContext,
    ) -> PerformanceAnalysisResult:

        ast_report, parsed_files = (
            self.ast_analyzer.analyze_with_trees(
                context
            )
        )

        return self.analyze_parsed(
            ast_report,
            parsed_files,
        )