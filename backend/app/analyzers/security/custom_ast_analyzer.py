from collections import Counter
from time import perf_counter

from app.analyzers.python_ast_analyzer import PythonASTAnalyzer

from app.rules.engine import RuleEngine
from app.rules.security.default_registry import (
    create_default_security_registry,
)

from app.core.security_policy import (
    MAX_SECURITY_FINDINGS,
    MAX_SECURITY_WARNINGS,
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus,
    AnalysisWarning,
)

from app.schemas.security import (
    SecurityFinding,
    SecurityAnalysisResult,
    SecurityAnalysisStatistics,
    SeverityStatistics,
)


class CustomASTSecurityAnalyzer:

    def __init__(self, registry=None):

        self.ast_analyzer = PythonASTAnalyzer()

        self.registry = (
            registry
            if registry is not None
            else create_default_security_registry()
        )

        self.engine = RuleEngine(self.registry)

    @property
    def name(self):
        return "custom_ast_security_analyzer"

    @staticmethod
    def build_statistics(
        ast_report,
        findings,
        analyzed_files,
    ):

        ast_stats = ast_report.statistics

        severity_counts = Counter(
            finding.severity.value
            for finding in findings
        )

        finding_type_counts = Counter(
            finding.finding_type.value
            for finding in findings
        )

        scanner_counts = Counter(
            finding.security.scanner.value
            for finding in findings
        )

        execution_failures = max(
            0,
            ast_stats.parsed_files - analyzed_files,
        )

        return SecurityAnalysisStatistics(
            total_candidate_files=ast_stats.total_python_files,
            analyzed_files=analyzed_files,
            skipped_files=ast_stats.skipped_files,
            failed_files=(
                ast_stats.failed_files + execution_failures
            ),
            total_findings=len(findings),
            affected_files=len({
                finding.location.file_path
                for finding in findings
            }),
            severity_counts=SeverityStatistics(
                critical=severity_counts["critical"],
                high=severity_counts["high"],
                medium=severity_counts["medium"],
                low=severity_counts["low"],
                info=severity_counts["info"],
            ),
            finding_type_counts=dict(finding_type_counts),
            scanner_finding_counts=dict(scanner_counts),
        )

    def analyze(
        self,
        context: RepositoryContext,
    ) -> SecurityAnalysisResult:

        ast_report, parsed_files = (
            self.ast_analyzer.analyze_with_trees(context)
        )
        return self.analyze_parsed(ast_report, parsed_files)

    def analyze_parsed(self, ast_report, parsed_files) -> SecurityAnalysisResult:
        started = perf_counter()

        warnings = list(ast_report.warnings)

        findings = []
        rule_results = []
        analyzed_files = 0
        findings_truncated = False

        if parsed_files:

            execution = self.engine.execute(parsed_files)

            rule_results = execution.rule_results

            warnings.extend(execution.warnings)

            analyzed_paths = set(execution.analyzed_paths)

            findings = [
                finding
                for finding in execution.findings
                if isinstance(finding, SecurityFinding)
                and finding.location.file_path in analyzed_paths
            ]

            analyzed_files = len(analyzed_paths)

            findings_truncated = (
                execution.findings_truncated
                or len(findings) > MAX_SECURITY_FINDINGS
            )

            findings = findings[:MAX_SECURITY_FINDINGS]

            incomplete_rules = any(
                result.status.value != "success"
                for result in rule_results
            )

            if incomplete_rules:

                warnings.append(
                    AnalysisWarning(
                        code="SECURITY_RULE_EXECUTION_INCOMPLETE",
                        message=(
                            "Some custom security rules "
                            "did not complete successfully"
                        ),
                    )
                )

            if execution.warnings_truncated:

                warnings.append(
                    AnalysisWarning(
                        code="SECURITY_WARNINGS_TRUNCATED",
                        message="Some rule warnings were omitted",
                    )
                )

        statistics = self.build_statistics(
            ast_report,
            findings,
            analyzed_files,
        )

        status = AnalysisStatus.SUCCESS
        error_message = None

        if analyzed_files == 0:

            if statistics.failed_files:

                status = AnalysisStatus.FAILED

                error_message = (
                    "Custom AST security analysis failed"
                )

            else:

                status = AnalysisStatus.SKIPPED

        elif (
            warnings
            or statistics.skipped_files
            or statistics.failed_files
            or findings_truncated
            or ast_report.tree_truncated
            or ast_report.parsing_limit_reached
        ):

            status = AnalysisStatus.PARTIAL

        if findings_truncated:

            warnings.append(
                AnalysisWarning(
                    code="CUSTOM_SECURITY_FINDINGS_TRUNCATED",
                    message=(
                        "Custom security finding limit reached"
                    ),
                )
            )

        return SecurityAnalysisResult(
            analyzer_name=self.name,
            status=status,
            error_message=error_message,
            warnings=warnings[:MAX_SECURITY_WARNINGS],
            findings=findings,
            rule_results=rule_results,
            statistics=statistics,
            tree_truncated=ast_report.tree_truncated,
            findings_truncated=findings_truncated,
            duration_ms=round(
                (perf_counter() - started) * 1000,
                2,
            ),
        )
