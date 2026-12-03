from collections import Counter

from app.core.security_scoring_policy import (
    SECURITY_SCORING_VERSION,
    MAX_SECURITY_SCORE,
    SECURITY_SEVERITY_WEIGHTS,
    SECURITY_CONFIDENCE_WEIGHTS,
    UNKNOWN_DEPENDENCY_SEVERITY_WEIGHT,
    SECURITY_GRADE_THRESHOLDS,
    MAX_PRIORITY_SECURITY_FINDINGS,
    MAX_SECURITY_ASSESSMENT_REASONS,
    REQUIRED_SECURITY_SCANNERS,
    SEVERITY_PRIORITY,
)

from app.metrics.security_deduplication import (
    SecurityFindingDeduplicator,
)

from app.schemas.finding import (
    FindingSeverity,
    FindingType,
)

from app.schemas.security import (
    SecurityFinding,
    SecurityScannerType,
)

from app.schemas.intelligence import AnalysisStatus

from app.schemas.security_assessment import (
    SecurityAssessment,
    SecurityAssessmentStatus,
    SecurityGrade,
    SecurityRiskLevel,
    SecuritySeverityCounts,
    SecurityPriorityFinding,
    ScannerCoverage,
)


class SecurityScoringEngine:

    def __init__(self):

        self.deduplicator = (
            SecurityFindingDeduplicator()
        )

    @staticmethod
    def is_unknown_dependency_severity(
        finding: SecurityFinding,
    ) -> bool:

        return (
            finding.security.scanner
            == SecurityScannerType.OSV

            and finding.finding_type
            == FindingType.VULNERABLE_DEPENDENCY

            and finding.severity
            == FindingSeverity.INFO
        )

    def calculate_finding_penalty(
        self,
        finding: SecurityFinding,
    ) -> float:

        weight = SECURITY_SEVERITY_WEIGHTS[
            finding.severity
        ]

        if self.is_unknown_dependency_severity(
            finding
        ):
            weight = (
                UNKNOWN_DEPENDENCY_SEVERITY_WEIGHT
            )

        confidence = SECURITY_CONFIDENCE_WEIGHTS[
            finding.confidence
        ]

        return round(
            weight * confidence,
            4,
        )

    @staticmethod
    def calculate_grade(score: float) -> SecurityGrade:

        for threshold, grade in (
            SECURITY_GRADE_THRESHOLDS
        ):
            if score >= threshold:
                return SecurityGrade(grade)

        return SecurityGrade.E

    def calculate_severity_counts(self, findings):

        counts = Counter(
            finding.severity.value
            for finding in findings
        )

        unknown = sum(
            self.is_unknown_dependency_severity(
                finding
            )
            for finding in findings
        )

        return SecuritySeverityCounts(
            critical=counts["critical"],
            high=counts["high"],
            medium=counts["medium"],
            low=counts["low"],
            info=counts["info"],
            unknown_dependency_severity=unknown,
        )

    @staticmethod
    def calculate_risk_level(
        counts: SecuritySeverityCounts,
        assessment_status: SecurityAssessmentStatus,
    ) -> SecurityRiskLevel:

        if counts.critical:
            return SecurityRiskLevel.CRITICAL

        if counts.high:
            return SecurityRiskLevel.HIGH

        if (
            counts.medium
            or counts.unknown_dependency_severity
        ):
            return SecurityRiskLevel.MEDIUM

        if counts.low:
            return SecurityRiskLevel.LOW

        if assessment_status != (
            SecurityAssessmentStatus.COMPLETE
        ):
            return SecurityRiskLevel.UNKNOWN

        return SecurityRiskLevel.MINIMAL

    @staticmethod
    def calculate_coverage(
        scanner_coverage: list[ScannerCoverage],
    ) -> float | None:

        if not scanner_coverage:
            return None

        supplied_scanners = {
            item.scanner.value
            for item in scanner_coverage
        }

        missing_scanners = (
            REQUIRED_SECURITY_SCANNERS
            - supplied_scanners
        )

        percentages = [
            0.0
            for _ in missing_scanners
        ]

        for item in scanner_coverage:

            if not item.applicable:
                continue

            percentage = item.coverage_percentage

            percentages.append(
                percentage
                if percentage is not None
                else 0.0
            )

        if not percentages:
            return None

        return round(
            sum(percentages) / len(percentages),
            2,
        )

    @staticmethod
    def determine_status(
        scanner_coverage: list[ScannerCoverage],
        *,
        tree_truncated: bool,
        findings_truncated: bool,
        retrieval_incomplete: bool,
    ):

        reasons = []

        supplied_scanners = {
            item.scanner.value
            for item in scanner_coverage
        }

        missing_scanners = (
            REQUIRED_SECURITY_SCANNERS
            - supplied_scanners
        )

        for scanner in sorted(missing_scanners):

            reasons.append(
                f"Required scanner missing: {scanner}"
            )

        if tree_truncated:
            reasons.append(
                "Repository tree was truncated"
            )

        if findings_truncated:
            reasons.append(
                "Security findings were truncated"
            )

        if retrieval_incomplete:
            reasons.append(
                "Repository content retrieval was incomplete"
            )

        analyzed_items = 0

        for item in scanner_coverage:

            if not item.applicable:
                continue

            analyzed_items += item.analyzed_items

            scanner = item.scanner.value

            if item.status != AnalysisStatus.SUCCESS:

                reasons.append(
                    f"Scanner incomplete: {scanner}"
                )

            if (
                item.total_items == 0
                or item.skipped_items
                or item.failed_items
                or item.coverage_incomplete
            ):
                reasons.append(
                    f"Incomplete coverage: {scanner}"
                )

            if item.findings_truncated:

                reasons.append(
                    f"Scanner findings truncated: {scanner}"
                )

        if analyzed_items == 0:

            reasons.append(
                "No analyzed resources available"
            )

            return (
                SecurityAssessmentStatus.UNAVAILABLE,
                reasons,
            )

        if reasons:

            return (
                SecurityAssessmentStatus.PROVISIONAL,
                reasons,
            )

        return (
            SecurityAssessmentStatus.COMPLETE,
            [],
        )

    def get_priority_findings(self, groups):

        entries = []

        for group in groups:

            primary = group.primary_finding

            penalty = max(
                self.calculate_finding_penalty(finding)

                for finding in [
                    primary,
                    *group.supporting_findings,
                ]
            )

            entries.append(
                SecurityPriorityFinding(
                    fingerprint=primary.fingerprint,
                    rule_id=primary.rule_id,
                    title=primary.title,
                    severity=primary.severity,
                    file_path=primary.location.file_path,
                    start_line=primary.location.start_line,
                    penalty=penalty,
                )
            )

        entries.sort(
            key=lambda item: (
                SEVERITY_PRIORITY[item.severity],
                -item.penalty,
                item.file_path,
                item.start_line,
                item.rule_id,
                item.fingerprint,
            )
        )

        return entries[
            :MAX_PRIORITY_SECURITY_FINDINGS
        ]

    def assess(
        self,
        findings: list[SecurityFinding],
        scanner_coverage: list[ScannerCoverage],
        *,
        tree_truncated: bool = False,
        findings_truncated: bool = False,
        retrieval_incomplete: bool = False,
    ) -> SecurityAssessment:

        deduplicated = (
            self.deduplicator.deduplicate(findings)
        )

        unique_findings = deduplicated.findings

        severity_counts = (
            self.calculate_severity_counts(
                unique_findings
            )
        )

        total_penalty = round(
            sum(
                max(
                    self.calculate_finding_penalty(
                        finding
                    )

                    for finding in [
                        group.primary_finding,
                        *group.supporting_findings,
                    ]
                )

                for group in deduplicated.groups
            ),
            4,
        )

        coverage = self.calculate_coverage(
            scanner_coverage
        )

        status, reasons = self.determine_status(
            scanner_coverage,
            tree_truncated=tree_truncated,
            findings_truncated=findings_truncated,
            retrieval_incomplete=retrieval_incomplete,
        )

        risk_level = self.calculate_risk_level(
            severity_counts,
            status,
        )

        if (
            severity_counts.unknown_dependency_severity
            and status
            == SecurityAssessmentStatus.COMPLETE
        ):
            status = (
                SecurityAssessmentStatus.PROVISIONAL
            )

        if severity_counts.unknown_dependency_severity:

            reasons.append(
                "Some dependency vulnerabilities have "
                "unclassified severity"
            )

        score = None

        grade = None

        if status != (
            SecurityAssessmentStatus.UNAVAILABLE
        ):

            score = round(
                max(
                    0.0,
                    MAX_SECURITY_SCORE - total_penalty,
                ),
                2,
            )

            grade = self.calculate_grade(score)

        return SecurityAssessment(
            scoring_version=SECURITY_SCORING_VERSION,
            status=status,
            score=score,
            grade=grade,
            risk_level=risk_level,
            total_penalty=total_penalty,
            coverage_percentage=coverage,
            original_findings=(
                deduplicated.original_findings
            ),
            unique_findings=(
                deduplicated.unique_findings
            ),
            duplicate_findings=(
                deduplicated.duplicate_findings
            ),
            severity_counts=severity_counts,
            scanner_coverage=sorted(
                scanner_coverage,
                key=lambda item: item.scanner.value,
            ),
            priority_findings=(
                self.get_priority_findings(
                    deduplicated.groups
                )
            ),
            reasons=list(dict.fromkeys(reasons))[
                :MAX_SECURITY_ASSESSMENT_REASONS
            ],
        )