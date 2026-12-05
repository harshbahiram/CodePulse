from time import perf_counter

from app.analyzers.security.custom_ast_analyzer import (
    CustomASTSecurityAnalyzer,
)

from app.analyzers.security.coverage import (
    SecurityCoverageBuilder,
)

from app.scanners.security.secret_scanner import SecretScanner

from app.scanners.security.bandit_scanner import BanditScanner

from app.scanners.security.dependency_scanner import (
    DependencySecurityScanner,
)

from app.metrics.security_deduplication import (
    SecurityFindingDeduplicator,
)

from app.metrics.security_scoring import (
    SecurityScoringEngine,
)

from app.core.security_policy import (
    MAX_SECURITY_FINDINGS,
    MAX_SECURITY_WARNINGS,
)

from app.schemas.intelligence import (
    AnalyzerResult,
    AnalysisStatus,
    AnalysisWarning,
    RepositoryContext,
)

from app.schemas.security import (
    SecurityFinding,
    SecurityScannerType,
)

from app.schemas.security_assessment import (
    SecurityAssessmentStatus,
)

from app.schemas.security_report import (
    SecurityScannerReports,
    SecurityPipelineResult,
)


class SecurityAnalysisOrchestrator:

    def __init__(
        self,
        custom_ast=None,
        secret_scanner=None,
        bandit_scanner=None,
        dependency_scanner=None,
    ):

        self.custom_ast = (
            custom_ast
            if custom_ast is not None
            else CustomASTSecurityAnalyzer()
        )

        self.secret_scanner = (
            secret_scanner
            if secret_scanner is not None
            else SecretScanner()
        )

        self.bandit_scanner = (
            bandit_scanner
            if bandit_scanner is not None
            else BanditScanner()
        )

        self.dependency_scanner = (
            dependency_scanner
            if dependency_scanner is not None
            else DependencySecurityScanner()
        )

        self.coverage_builder = SecurityCoverageBuilder()

        self.deduplicator = SecurityFindingDeduplicator()

        self.scoring_engine = SecurityScoringEngine()

    @staticmethod
    def _failed_result(name):

        return AnalyzerResult(
            analyzer_name=name,
            status=AnalysisStatus.FAILED,
            error_message="Security scanner execution failed",
            warnings=[
                AnalysisWarning(
                    code="SECURITY_SCANNER_FAILED",
                    message=(
                        f"Security scanner could not complete: {name}"
                    ),
                )
            ],
        )

    def _run_scanner(
        self,
        scanner,
        scanner_type,
        coverage_adapter,
        context,
        discovery_complete,
        parsed=None,
    ):

        try:

            if parsed is not None and scanner_type == SecurityScannerType.CUSTOM_AST:
                result = scanner.analyze_parsed(*parsed)
            else:
                result = scanner.analyze(context)

            if not isinstance(result, AnalyzerResult):

                raise TypeError(
                    "Invalid scanner result"
                )

            findings = getattr(result, "findings", [])

            if not isinstance(findings, list):

                raise TypeError(
                    "Invalid scanner findings"
                )

            for finding in findings:

                if not isinstance(finding, SecurityFinding):

                    raise TypeError(
                        "Invalid security finding"
                    )

                if finding.security.scanner != scanner_type:

                    raise ValueError(
                        "Unexpected scanner attribution"
                    )

            coverage = coverage_adapter(
                result,
                discovery_complete=discovery_complete,
            )

            return result, coverage

        except Exception:

            # Never include raw exceptions because they
            # may contain repository content or credentials.

            return (
                self._failed_result(scanner_type.value),
                self.coverage_builder.unavailable(
                    scanner_type
                ),
            )

    @staticmethod
    def _collect_warnings(results):

        warnings = []
        seen = set()

        for result in results:

            for warning in result.warnings:

                key = (
                    warning.code,
                    warning.message,
                    warning.file_path,
                )

                if key in seen:
                    continue

                seen.add(key)
                warnings.append(warning)

        return warnings

    def _group_sort_key(self, group):

        findings = [
            group.primary_finding,
            *group.supporting_findings,
        ]

        penalty = max(
            self.scoring_engine.calculate_finding_penalty(
                finding
            )
            for finding in findings
        )

        severity_order = {
            "critical": 0,
            "high": 1,
            "medium": 2,
            "low": 3,
            "info": 4,
        }

        primary = group.primary_finding

        return (
            severity_order[primary.severity.value],
            -penalty,
            primary.location.file_path,
            primary.location.start_line,
            primary.fingerprint,
        )

    def analyze(
        self,
        context: RepositoryContext,
        *,
        retrieval_incomplete=False,
        parsed=None,
    ) -> SecurityPipelineResult:

        started = perf_counter()

        discovery_complete = not (
            context.tree.truncated
            or retrieval_incomplete
        )

        scanner_configurations = [
            (
                self.custom_ast,
                SecurityScannerType.CUSTOM_AST,
                self.coverage_builder.custom_ast,
            ),
            (
                self.secret_scanner,
                SecurityScannerType.SECRET_SCANNER,
                self.coverage_builder.secrets,
            ),
            (
                self.bandit_scanner,
                SecurityScannerType.BANDIT,
                self.coverage_builder.bandit,
            ),
            (
                self.dependency_scanner,
                SecurityScannerType.OSV,
                self.coverage_builder.dependencies,
            ),
        ]

        results = {}
        scanner_coverage = []
        raw_findings = []

        for scanner, scanner_type, adapter in (
            scanner_configurations
        ):

            result, coverage = self._run_scanner(
                scanner=scanner,
                scanner_type=scanner_type,
                coverage_adapter=adapter,
                context=context,
                discovery_complete=discovery_complete,
                parsed=parsed,
            )

            results[scanner_type] = result

            scanner_coverage.append(coverage)

            raw_findings.extend(
                getattr(result, "findings", [])
            )

        deduplicated = self.deduplicator.deduplicate(
            raw_findings
        )

        ordered_groups = sorted(
            deduplicated.groups,
            key=self._group_sort_key,
        )

        findings_truncated = (
            len(ordered_groups) > MAX_SECURITY_FINDINGS
            or any(
                coverage.findings_truncated
                for coverage in scanner_coverage
            )
        )

        retained_groups = ordered_groups[
            :MAX_SECURITY_FINDINGS
        ]

        retained_raw_findings = []

        for group in retained_groups:

            retained_raw_findings.append(
                group.primary_finding
            )

            retained_raw_findings.extend(
                group.supporting_findings
            )

        assessment = self.scoring_engine.assess(
            retained_raw_findings,
            scanner_coverage,
            tree_truncated=context.tree.truncated,
            findings_truncated=findings_truncated,
            retrieval_incomplete=retrieval_incomplete,
        )

        # Reuse the same retained findings for the report
        # and assessment to keep their counts consistent.

        final_deduplication = self.deduplicator.deduplicate(
            retained_raw_findings
        )

        final_groups = sorted(
            final_deduplication.groups,
            key=self._group_sort_key,
        )

        findings = [
            group.primary_finding
            for group in final_groups
        ]

        retained_fingerprints = {
            finding.fingerprint
            for finding in retained_raw_findings
        }

        dependency_result = results[
            SecurityScannerType.OSV
        ]

        dependency_vulnerabilities = [
            item
            for item in getattr(
                dependency_result,
                "vulnerabilities",
                [],
            )
            if item.finding_fingerprint
            in retained_fingerprints
        ]

        warnings = self._collect_warnings(
            results.values()
        )

        if findings_truncated:

            warnings.append(
                AnalysisWarning(
                    code="UNIFIED_SECURITY_FINDINGS_TRUNCATED",
                    message=(
                        "Some security findings were omitted "
                        "because an analysis limit was reached"
                    ),
                )
            )

        if assessment.status == (
            SecurityAssessmentStatus.COMPLETE
        ):

            status = AnalysisStatus.SUCCESS

        elif assessment.status == (
            SecurityAssessmentStatus.PROVISIONAL
        ):

            status = AnalysisStatus.PARTIAL

        elif any(
            result.status == AnalysisStatus.FAILED
            for result in results.values()
        ):

            status = AnalysisStatus.FAILED

        else:

            status = AnalysisStatus.SKIPPED

        if (
            status == AnalysisStatus.SKIPPED
            and findings
        ):
            status = AnalysisStatus.PARTIAL

        return SecurityPipelineResult(
            status=status,
            scanners=SecurityScannerReports(
                custom_ast=results[
                    SecurityScannerType.CUSTOM_AST
                ],
                secrets=results[
                    SecurityScannerType.SECRET_SCANNER
                ],
                bandit=results[
                    SecurityScannerType.BANDIT
                ],
                dependencies=results[
                    SecurityScannerType.OSV
                ],
            ),
            findings=findings,
            finding_groups=final_groups,
            dependency_vulnerabilities=(
                dependency_vulnerabilities
            ),
            assessment=assessment,
            warnings=warnings[:MAX_SECURITY_WARNINGS],
            findings_truncated=findings_truncated,
            duration_ms=round(
                (perf_counter() - started) * 1000,
                2,
            ),
        )
