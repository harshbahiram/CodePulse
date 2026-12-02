from collections import Counter
from time import perf_counter

from app.analyzers.base import BaseAnalyzer

from app.analyzers.python_ast_analyzer import (
    PythonASTAnalyzer
)

from app.parsers.python_parser import (
    ParsedPythonFile
)

from app.schemas.python_ast import (
    PythonASTAnalysisResult
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus,
    AnalysisWarning
)

from app.schemas.code_quality import (
    CodeQualityAnalysisResult,
    CodeQualityStatistics,
    SeverityStatistics,
    RuleExecutionStatus
)

from app.schemas.rule_config import (
    RuleConfiguration
)

from app.rules.registry import RuleRegistry

from app.rules.engine import RuleEngine

from app.core.quality_policy import (
    MAX_QUALITY_ANALYZED_FILES
)

from app.rules.quality.default_registry import (
    create_default_quality_registry
)

from app.metrics.repository_metrics import (
    RepositoryMetricsCalculator
)

from app.metrics.quality_scoring import (
    QualityScoringEngine
)

class CodeQualityAnalyzer(
    BaseAnalyzer[CodeQualityAnalysisResult]
):

    def __init__(
        self,
        registry: RuleRegistry | None = None,
        configuration: RuleConfiguration | None = None
    ):

        self.registry = (
            registry
            if registry is not None
            else create_default_quality_registry()
        )

        self.configuration = (
            configuration
            or RuleConfiguration()
        )

        self.ast_analyzer = PythonASTAnalyzer()

        self.metrics_calculator = RepositoryMetricsCalculator()

        self.scoring_engine = QualityScoringEngine()

    @property
    def name(self) -> str:

        return "code_quality_analyzer"

    def _calculate_statistics(
        self,
        ast_report,
        engine_result
    ) -> CodeQualityStatistics:

        findings = engine_result.findings

        rule_results = engine_result.rule_results

        severity_counts = Counter(
            finding.severity.value
            for finding in findings
        )

        type_counts = Counter(
            finding.finding_type.value
            for finding in findings
        )

        rule_counts = Counter(
            result.status
            for result in rule_results
        )

        affected_files = {
            location.file_path
            for finding in findings
            for location in [finding.location, *finding.related_locations]
        }

        total_candidates = (
            ast_report.statistics.total_python_files
        )

        failed_files = (
            ast_report.statistics.failed_files
        )

        analyzed_files = len(
            engine_result.analyzed_paths
        )

        skipped_files = (
            total_candidates
            - analyzed_files
            - failed_files
        )

        return CodeQualityStatistics(
            total_candidate_files=total_candidates,

            analyzed_files=analyzed_files,

            skipped_files=skipped_files,

            failed_files=failed_files,

            total_rules=len(rule_results),

            successful_rules=rule_counts[
                RuleExecutionStatus.SUCCESS
            ],

            partial_rules=rule_counts[
                RuleExecutionStatus.PARTIAL
            ],

            failed_rules=rule_counts[
                RuleExecutionStatus.FAILED
            ],

            skipped_rules=rule_counts[
                RuleExecutionStatus.SKIPPED
            ],

            total_findings=len(findings),

            affected_files=len(affected_files),

            severity_counts=SeverityStatistics(
                **dict(severity_counts)
            ),

            finding_type_counts=dict(type_counts)
        )

    def _determine_status(
        self,
        statistics,
        warnings
    ) -> AnalysisStatus:

        usable_rules = (
            statistics.successful_rules
            + statistics.partial_rules
        )

        if usable_rules == 0:

            if statistics.failed_rules:

                return AnalysisStatus.FAILED

            return AnalysisStatus.SKIPPED

        if (
            warnings
            or statistics.partial_rules
            or statistics.failed_rules
            or statistics.failed_files
            or statistics.skipped_files
        ):

            return AnalysisStatus.PARTIAL

        return AnalysisStatus.SUCCESS

    def analyze_parsed(
        self,
        ast_report: PythonASTAnalysisResult,
        parsed_files: dict[str, ParsedPythonFile]
    ) -> CodeQualityAnalysisResult:

        started_at = perf_counter()

        warnings = list(ast_report.warnings)

        selected_paths = sorted(
            parsed_files
        )[:MAX_QUALITY_ANALYZED_FILES]

        selected_files = {
            path: parsed_files[path]
            for path in selected_paths
        }

        if len(selected_files) < len(parsed_files):

            warnings.append(
                AnalysisWarning(
                    code="QUALITY_FILE_LIMIT_REACHED",
                    message=(
                        "Code quality file limit reached"
                    )
                )
            )

        engine = RuleEngine(
            registry=self.registry,
            configuration=self.configuration
        )

        engine_result = engine.execute(
            selected_files
        )

        repository_metrics = None

        quality_assessment = None

        try:

            analyzed_files = {
                path: parsed_files[path]

                for path in engine_result.analyzed_paths

                if path in parsed_files
            }

            repository_metrics = (
                self.metrics_calculator.calculate(
                    analyzed_files
                )
            )

            quality_assessment = (
                self.scoring_engine.calculate(
                    metrics=repository_metrics,

                    findings=engine_result.findings,

                    rule_results=engine_result.rule_results,

                    candidate_files=(
                        ast_report.statistics
                        .total_python_files
                    ),

                    tree_truncated=ast_report.tree_truncated,

                    findings_truncated=(
                        engine_result.findings_truncated
                    )
                )
            )

        except Exception:

            warnings.append(
                AnalysisWarning(
                    code="QUALITY_METRICS_FAILED",

                    message=(
                        "Repository quality metrics "
                        "or scoring could not be calculated"
                    )
                )
            )

        warnings.extend(
            engine_result.warnings
        )

        if engine_result.findings_truncated:

            warnings.append(
                AnalysisWarning(
                    code="QUALITY_FINDINGS_TRUNCATED",
                    message=(
                        "Some findings were omitted "
                        "because of collection limits"
                    )
                )
            )

        if engine_result.warnings_truncated:

            warnings.append(
                AnalysisWarning(
                    code="QUALITY_WARNINGS_TRUNCATED",
                    message="Rule warning limit reached"
                )
            )

        if not self.registry.total_rules:

            warnings.append(
                AnalysisWarning(
                    code="NO_QUALITY_RULES_REGISTERED",
                    message=(
                        "No code quality rules are registered"
                    )
                )
            )

        statistics = self._calculate_statistics(
            ast_report,
            engine_result
        )

        status = self._determine_status(
            statistics,
            warnings
        )

        duration_ms = round(
            (perf_counter() - started_at) * 1000,
            2
        )

        return CodeQualityAnalysisResult(
            analyzer_name=self.name,

            status=status,

            warnings=warnings,

            error_message=(
                "All executed quality rules failed"
                if status == AnalysisStatus.FAILED
                else None
            ),

            findings=engine_result.findings,

            rule_results=engine_result.rule_results,

            metrics=repository_metrics,

            quality_assessment=quality_assessment,

            statistics=statistics,

            tree_truncated=ast_report.tree_truncated,

            findings_truncated=(
                engine_result.findings_truncated
            ),

            duration_ms=duration_ms
        )

    def analyze(
        self,
        context: RepositoryContext
    ) -> CodeQualityAnalysisResult:

        ast_report, parsed_files = (
            self.ast_analyzer.analyze_with_trees(
                context
            )
        )

        return self.analyze_parsed(
            ast_report,
            parsed_files
        )

