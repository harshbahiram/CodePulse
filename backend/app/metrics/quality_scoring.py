from collections import defaultdict
from collections.abc import Sequence

from app.core.scoring_policy import (
    SCORING_VERSION,
    MIN_SCORING_LINES,
    DUPLICATION_PENALTY_MULTIPLIER,
    SEVERITY_WEIGHTS,
    DIMENSION_WEIGHTS,
    RULE_DIMENSIONS,
    REQUIRED_SCORING_RULES,
    GRADE_THRESHOLDS
)

from app.schemas.finding import Finding

from app.schemas.code_quality import (
    RuleExecutionResult,
    RuleExecutionStatus
)

from app.schemas.quality_metrics import (
    RepositoryQualityMetrics,
    QualityAssessment,
    QualityDimensionScores,
    QualityScoreStatus,
    QualityGrade
)

class QualityScoringEngine:

    @staticmethod
    def _clamp(value):

        return round(
            max(0.0, min(100.0, value)),
            2
        )

    @staticmethod
    def _grade(score):

        for threshold, grade in GRADE_THRESHOLDS:

            if score >= threshold:

                return QualityGrade(grade)

        return QualityGrade.E

    @staticmethod
    def _coverage(
        analyzed_files,
        candidate_files
    ):

        if candidate_files <= 0:

            return 0.0

        return round(
            min(
                100.0,

                analyzed_files
                / candidate_files
                * 100
            ),
            2
        )

    @staticmethod
    def _weighted_findings(findings):

        return sum(
            SEVERITY_WEIGHTS[finding.severity]

            for finding in findings

            if finding.rule_id in RULE_DIMENSIONS
        )

    def calculate(
        self,
        *,
        metrics: RepositoryQualityMetrics,

        findings: Sequence[Finding],

        rule_results: Sequence[RuleExecutionResult],

        candidate_files: int,

        tree_truncated: bool = False,

        findings_truncated: bool = False
    ) -> QualityAssessment:

        coverage = self._coverage(
            metrics.total_files,
            candidate_files
        )

        weighted_findings = self._weighted_findings(
            findings
        )

        density = (
            round(
                len(findings)
                / metrics.non_empty_lines
                * 1000,
                2
            )

            if metrics.non_empty_lines > 0

            else 0.0
        )

        unavailable_reasons = []

        if metrics.non_empty_lines == 0:

            unavailable_reasons.append(
                "No non-empty source lines analyzed"
            )

        result_map = {
            result.rule_id: result

            for result in rule_results
        }

        for rule_id in sorted(REQUIRED_SCORING_RULES):

            result = result_map.get(rule_id)

            if result is None:

                unavailable_reasons.append(
                    f"Required rule {rule_id} is missing"
                )

                continue

            if result.status in {
                RuleExecutionStatus.FAILED,

                RuleExecutionStatus.SKIPPED
            }:

                unavailable_reasons.append(
                    f"Required rule {rule_id} "
                    f"is {result.status.value}"
                )

        if unavailable_reasons:

            return QualityAssessment(
                scoring_version=SCORING_VERSION,

                status=QualityScoreStatus.UNAVAILABLE,

                weighted_findings=weighted_findings,

                findings_per_kloc=density,

                analysis_coverage=coverage,

                reasons=unavailable_reasons
            )

        provisional_reasons = []

        if coverage < 100:

            provisional_reasons.append(
                "Not all candidate files were analyzed"
            )

        if tree_truncated:

            provisional_reasons.append(
                "Repository tree was truncated"
            )

        if findings_truncated:

            provisional_reasons.append(
                "Finding collection was truncated"
            )

        if metrics.duplication_truncated:

            provisional_reasons.append(
                "Duplication analysis was truncated"
            )

        for rule_id in sorted(REQUIRED_SCORING_RULES):

            result = result_map[rule_id]

            if (
                result.status == RuleExecutionStatus.PARTIAL

                or result.findings_truncated

                or result.analyzed_files < metrics.total_files
            ):

                provisional_reasons.append(
                    f"Rule {rule_id} has incomplete analysis"
                )

        penalties = defaultdict(float)

        for finding in findings:

            dimension = RULE_DIMENSIONS.get(
                finding.rule_id
            )

            if dimension is None:

                continue

            if dimension == "duplication":

                # Duplication is scored using measured
                # duplicated lines instead of group counts.
                continue

            penalties[dimension] += (
                SEVERITY_WEIGHTS[finding.severity]
            )

        normalized_lines = max(
            MIN_SCORING_LINES,

            metrics.non_empty_lines
        )

        dimension_values = {}

        for dimension in DIMENSION_WEIGHTS:

            if dimension == "duplication":

                dimension_values[dimension] = (
                    self._clamp(
                        100
                        - metrics.duplication_percentage
                        * DUPLICATION_PENALTY_MULTIPLIER
                    )
                )

                continue

            penalty = (
                penalties[dimension]
                * 1000
                / normalized_lines
            )

            dimension_values[dimension] = (
                self._clamp(
                    100 - penalty
                )
            )

        dimensions = QualityDimensionScores(
            **dimension_values
        )

        score = self._clamp(
            sum(
                dimension_values[dimension]
                * weight

                for dimension, weight
                in DIMENSION_WEIGHTS.items()
            )
        )

        status = (
            QualityScoreStatus.PROVISIONAL

            if provisional_reasons

            else QualityScoreStatus.COMPLETE
        )

        return QualityAssessment(
            scoring_version=SCORING_VERSION,

            status=status,

            score=score,

            grade=self._grade(score),

            dimensions=dimensions,

            weighted_findings=weighted_findings,

            findings_per_kloc=density,

            analysis_coverage=coverage,

            reasons=provisional_reasons
        )

