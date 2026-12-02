import pytest

from app.core.scoring_policy import (
    REQUIRED_SCORING_RULES,
    DIMENSION_WEIGHTS
)

from app.metrics.quality_scoring import (
    QualityScoringEngine
)

from app.schemas.quality_metrics import (
    RepositoryQualityMetrics,
    QualityGrade,
    QualityScoreStatus
)

from app.schemas.code_quality import (
    RuleExecutionResult,
    RuleExecutionStatus
)

from app.schemas.finding import (
    Finding,
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence,
    FindingLocation
)


def make_rule_results():

    return [
        RuleExecutionResult(
            rule_id=rule_id,

            rule_name=rule_id,

            status=RuleExecutionStatus.SUCCESS,

            analyzed_files=1,

            failed_files=0,

            total_findings=0,

            duration_ms=1
        )

        for rule_id in sorted(
            REQUIRED_SCORING_RULES
        )
    ]


def make_finding(
    rule_id="CQ-001",

    severity=FindingSeverity.MEDIUM
):

    return Finding(
        rule_id=rule_id,

        title="Test finding",

        description="Test quality issue",

        category=FindingCategory.CODE_QUALITY,

        finding_type=FindingType.CODE_SMELL,

        severity=severity,

        confidence=FindingConfidence.HIGH,

        location=FindingLocation(
            file_path="main.py",
            start_line=1
        ),

        recommendation="Review the issue"
    )


def calculate(
    findings=None,

    rule_results=None,

    lines=1000,

    duplication=0,

    candidate_files=1,

    **kwargs
):

    metrics = RepositoryQualityMetrics(
        total_files=1,

        total_lines=lines,

        non_empty_lines=lines,

        duplication_percentage=duplication
    )

    return QualityScoringEngine().calculate(
        metrics=metrics,

        findings=(
            findings
            if findings is not None
            else []
        ),

        rule_results=(
            rule_results
            if rule_results is not None
            else make_rule_results()
        ),

        candidate_files=candidate_files,

        **kwargs
    )

def test_dimension_weights():

    assert sum(
        DIMENSION_WEIGHTS.values()
    ) == pytest.approx(1.0)


def test_clean_repository():

    result = calculate()

    assert result.score == 100

    assert result.grade == QualityGrade.A

    assert result.status == QualityScoreStatus.COMPLETE


def test_medium_finding_penalty():

    result = calculate(
        findings=[make_finding()]
    )

    assert result.dimensions.complexity == 95

    assert result.score == 98.75


def test_high_finding_penalty():

    result = calculate(
        findings=[
            make_finding(
                severity=FindingSeverity.HIGH
            )
        ]
    )

    assert result.dimensions.complexity == 90

    assert result.score == 97.5


def test_info_finding_no_penalty():

    result = calculate(
        findings=[
            make_finding(
                severity=FindingSeverity.INFO
            )
        ]
    )

    assert result.score == 100


def test_repository_size_normalization():

    result = calculate(
        findings=[make_finding()],

        lines=2000
    )

    assert result.dimensions.complexity == 97.5


def test_small_repository_denominator():

    result = calculate(
        findings=[make_finding()],

        lines=100
    )

    assert result.dimensions.complexity == 95


def test_duplication_score():

    result = calculate(
        duplication=10
    )

    assert result.dimensions.duplication == 80

    assert result.score == 96


def test_duplication_not_double_counted():

    result = calculate(
        findings=[
            make_finding("CQ-007")
        ],

        duplication=10
    )

    assert result.dimensions.duplication == 80

    assert result.score == 96


def test_score_clamping():

    result = calculate(
        findings=[
            make_finding(
                severity=FindingSeverity.CRITICAL
            )

            for _ in range(20)
        ]
    )

    assert result.dimensions.complexity == 0

    assert result.score == 75


def test_weighted_findings():

    result = calculate(
        findings=[
            make_finding(
                severity=FindingSeverity.HIGH
            ),

            make_finding(
                severity=FindingSeverity.LOW
            )
        ]
    )

    assert result.weighted_findings == 12


def test_finding_density():

    result = calculate(
        findings=[make_finding()],

        lines=500
    )

    assert result.findings_per_kloc == 2

@pytest.mark.parametrize(
    "score, expected",
    [
        (100, QualityGrade.A),

        (90, QualityGrade.A),

        (89.99, QualityGrade.B),

        (80, QualityGrade.B),

        (79.99, QualityGrade.C),

        (70, QualityGrade.C),

        (69.99, QualityGrade.D),

        (60, QualityGrade.D),

        (59.99, QualityGrade.E),

        (0, QualityGrade.E)
    ]
)
def test_grade_boundaries(
    score,
    expected
):

    assert QualityScoringEngine._grade(
        score
    ) == expected

def test_partial_coverage():

    result = calculate(
        candidate_files=2
    )

    assert result.analysis_coverage == 50

    assert result.status == (
        QualityScoreStatus.PROVISIONAL
    )


def test_truncated_tree():

    result = calculate(
        tree_truncated=True
    )

    assert result.status == (
        QualityScoreStatus.PROVISIONAL
    )


def test_truncated_findings():

    result = calculate(
        findings_truncated=True
    )

    assert result.status == (
        QualityScoreStatus.PROVISIONAL
    )


def test_no_source_lines():

    result = calculate(lines=0)

    assert result.status == (
        QualityScoreStatus.UNAVAILABLE
    )

    assert result.score is None

    assert result.grade is None


def test_missing_required_rule():

    rules = make_rule_results()

    rules.pop()

    result = calculate(
        rule_results=rules
    )

    assert result.status == (
        QualityScoreStatus.UNAVAILABLE
    )


@pytest.mark.parametrize(
    "status",
    [
        RuleExecutionStatus.FAILED,

        RuleExecutionStatus.SKIPPED
    ]
)
def test_unavailable_required_rule(status):

    rules = make_rule_results()

    rules[0].status = status

    result = calculate(
        rule_results=rules
    )

    assert result.score is None

    assert result.status == (
        QualityScoreStatus.UNAVAILABLE
    )


def test_partial_rule():

    rules = make_rule_results()

    rules[0].status = RuleExecutionStatus.PARTIAL

    result = calculate(
        rule_results=rules
    )

    assert result.status == (
        QualityScoreStatus.PROVISIONAL
    )


def test_incomplete_rule_file_coverage():

    rules = make_rule_results()

    rules[0].analyzed_files = 0

    result = calculate(
        rule_results=rules
    )

    assert result.status == (
        QualityScoreStatus.PROVISIONAL
    )


def test_duplication_truncated():

    metrics = RepositoryQualityMetrics(
        total_files=1,

        total_lines=1000,

        non_empty_lines=1000,

        duplication_truncated=True
    )

    result = QualityScoringEngine().calculate(
        metrics=metrics,

        findings=[],

        rule_results=make_rule_results(),

        candidate_files=1
    )

    assert result.status == (
        QualityScoreStatus.PROVISIONAL
    )


def test_unknown_rule_not_scored():

    result = calculate(
        findings=[
            make_finding("CQ-999")
        ]
    )

    assert result.score == 100


def test_deterministic_scoring():

    findings = [
        make_finding("CQ-001"),

        make_finding("CQ-011"),

        make_finding("CQ-015")
    ]

    first = calculate(
        findings=findings
    )

    second = calculate(
        findings=list(reversed(findings))
    )

    assert first == second

