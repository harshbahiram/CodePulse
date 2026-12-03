import pytest

from app.metrics.security_scoring import (
    SecurityScoringEngine,
)

from app.schemas.finding import (
    FindingSeverity,
    FindingConfidence,
    FindingType,
)

from app.schemas.security import SecurityScannerType

from app.schemas.intelligence import AnalysisStatus

from app.schemas.security_assessment import (
    ScannerCoverage,
    SecurityGrade,
    SecurityRiskLevel,
    SecurityAssessmentStatus,
)

from test_security_deduplication import (
    make_finding,
    make_bandit_finding,
)


def make_complete_coverage():

    return [
        ScannerCoverage(
            scanner=scanner,
            status=AnalysisStatus.SUCCESS,
            total_items=10,
            analyzed_items=10,
        )

        for scanner in SecurityScannerType
    ]


@pytest.mark.parametrize(
    "severity, expected",
    [
        (FindingSeverity.CRITICAL, 40),
        (FindingSeverity.HIGH, 20),
        (FindingSeverity.MEDIUM, 8),
        (FindingSeverity.LOW, 2),
        (FindingSeverity.INFO, 0),
    ],
)
def test_severity_weights(severity, expected):

    finding = make_finding(severity=severity)

    penalty = (
        SecurityScoringEngine()
        .calculate_finding_penalty(finding)
    )

    assert penalty == expected


@pytest.mark.parametrize(
    "confidence, expected",
    [
        (FindingConfidence.HIGH, 20),
        (FindingConfidence.MEDIUM, 15),
        (FindingConfidence.LOW, 10),
    ],
)
def test_confidence_weights(confidence, expected):

    finding = make_finding(
        confidence=confidence,
    )

    penalty = (
        SecurityScoringEngine()
        .calculate_finding_penalty(finding)
    )

    assert penalty == expected


@pytest.mark.parametrize(
    "score, expected",
    [
        (100, SecurityGrade.A),
        (90, SecurityGrade.A),
        (89, SecurityGrade.B),
        (80, SecurityGrade.B),
        (79, SecurityGrade.C),
        (70, SecurityGrade.C),
        (69, SecurityGrade.D),
        (60, SecurityGrade.D),
        (59, SecurityGrade.E),
        (0, SecurityGrade.E),
    ],
)
def test_grade_thresholds(score, expected):

    assert (
        SecurityScoringEngine()
        .calculate_grade(score)
        == expected
    )


def test_clean_repository():

    result = SecurityScoringEngine().assess(
        [],
        make_complete_coverage(),
    )

    assert result.score == 100

    assert result.grade == SecurityGrade.A

    assert (
        result.risk_level
        == SecurityRiskLevel.MINIMAL
    )

    assert (
        result.status
        == SecurityAssessmentStatus.COMPLETE
    )


def test_single_high_finding():

    result = SecurityScoringEngine().assess(
        [make_finding()],
        make_complete_coverage(),
    )

    assert result.score == 80

    assert result.grade == SecurityGrade.B

    assert result.risk_level == SecurityRiskLevel.HIGH


def test_critical_risk():

    finding = make_finding(
        severity=FindingSeverity.CRITICAL,
    )

    result = SecurityScoringEngine().assess(
        [finding],
        make_complete_coverage(),
    )

    assert result.score == 60

    assert (
        result.risk_level
        == SecurityRiskLevel.CRITICAL
    )


def test_score_cannot_be_negative():

    findings = [
        make_finding(
            severity=FindingSeverity.CRITICAL,
            line=index + 1,
        )

        for index in range(10)
    ]

    result = SecurityScoringEngine().assess(
        findings,
        make_complete_coverage(),
    )

    assert result.score == 0
    assert result.grade == SecurityGrade.E


def test_duplicate_penalty_applied_once():

    result = SecurityScoringEngine().assess(
        [
            make_finding(),
            make_bandit_finding(),
        ],
        make_complete_coverage(),
    )

    assert result.original_findings == 2
    assert result.unique_findings == 1
    assert result.duplicate_findings == 1
    assert result.total_penalty == 20
    assert result.score == 80


def test_unknown_osv_severity():

    finding = make_finding(
        rule_id="DEP-001",
        scanner=SecurityScannerType.OSV,
        severity=FindingSeverity.INFO,
        finding_type=FindingType.VULNERABLE_DEPENDENCY,
    )

    result = SecurityScoringEngine().assess(
        [finding],
        make_complete_coverage(),
    )

    assert result.total_penalty == 8
    assert result.score == 92

    assert (
        result.severity_counts.unknown_dependency_severity
        == 1
    )

    assert (
        result.risk_level
        == SecurityRiskLevel.MEDIUM
    )

    assert (
        result.status
        == SecurityAssessmentStatus.PROVISIONAL
    )


def test_partial_scanner_coverage():

    coverage = make_complete_coverage()

    coverage = [
        item
        for item in coverage
        if item.scanner != SecurityScannerType.BANDIT
    ]

    coverage.append(
        ScannerCoverage(
            scanner=SecurityScannerType.BANDIT,
            status=AnalysisStatus.PARTIAL,
            total_items=10,
            analyzed_items=5,
            skipped_items=5,
        )
    )

    result = SecurityScoringEngine().assess(
        [],
        coverage,
    )

    assert result.coverage_percentage == 87.5

    assert (
        result.status
        == SecurityAssessmentStatus.PROVISIONAL
    )

    assert result.risk_level == SecurityRiskLevel.UNKNOWN


def test_missing_scanner():

    coverage = [
        item
        for item in make_complete_coverage()
        if item.scanner != SecurityScannerType.OSV
    ]

    result = SecurityScoringEngine().assess(
        [],
        coverage,
    )

    assert (
        result.status
        == SecurityAssessmentStatus.PROVISIONAL
    )

    assert any(
        "Required scanner missing" in reason
        for reason in result.reasons
    )


def test_no_coverage():

    result = SecurityScoringEngine().assess(
        [],
        [],
    )

    assert result.score is None
    assert result.grade is None

    assert (
        result.status
        == SecurityAssessmentStatus.UNAVAILABLE
    )

    assert result.risk_level == SecurityRiskLevel.UNKNOWN


def test_non_applicable_scanner():

    coverage = [
        item
        for item in make_complete_coverage()
        if item.scanner != SecurityScannerType.OSV
    ]

    coverage.append(
        ScannerCoverage(
            scanner=SecurityScannerType.OSV,
            status=AnalysisStatus.SKIPPED,
            applicable=False,
        )
    )

    result = SecurityScoringEngine().assess(
        [],
        coverage,
    )

    assert result.coverage_percentage == 100

    assert (
        result.status
        == SecurityAssessmentStatus.COMPLETE
    )


def test_tree_truncated():

    result = SecurityScoringEngine().assess(
        [],
        make_complete_coverage(),
        tree_truncated=True,
    )

    assert (
        result.status
        == SecurityAssessmentStatus.PROVISIONAL
    )


def test_findings_truncated():

    result = SecurityScoringEngine().assess(
        [],
        make_complete_coverage(),
        findings_truncated=True,
    )

    assert (
        result.status
        == SecurityAssessmentStatus.PROVISIONAL
    )


def test_retrieval_incomplete():

    result = SecurityScoringEngine().assess(
        [],
        make_complete_coverage(),
        retrieval_incomplete=True,
    )

    assert (
        result.status
        == SecurityAssessmentStatus.PROVISIONAL
    )


def test_priority_findings():

    findings = [
        make_finding(
            severity=FindingSeverity.LOW,
            line=1,
        ),
        make_finding(
            severity=FindingSeverity.CRITICAL,
            line=2,
        ),
        make_finding(
            severity=FindingSeverity.HIGH,
            line=3,
        ),
    ]

    result = SecurityScoringEngine().assess(
        findings,
        make_complete_coverage(),
    )

    assert [
        item.severity
        for item in result.priority_findings
    ] == [
        FindingSeverity.CRITICAL,
        FindingSeverity.HIGH,
        FindingSeverity.LOW,
    ]


def test_priority_finding_limit():

    findings = [
        make_finding(line=index + 1)
        for index in range(20)
    ]

    result = SecurityScoringEngine().assess(
        findings,
        make_complete_coverage(),
    )

    assert len(result.priority_findings) == 10
    assert result.unique_findings == 20


def test_invalid_coverage_statistics():

    with pytest.raises(ValueError):

        ScannerCoverage(
            scanner=SecurityScannerType.BANDIT,
            status=AnalysisStatus.PARTIAL,
            total_items=10,
            analyzed_items=20,
        )


def test_invalid_successful_coverage():

    with pytest.raises(ValueError):

        ScannerCoverage(
            scanner=SecurityScannerType.BANDIT,
            status=AnalysisStatus.SUCCESS,
            total_items=10,
            analyzed_items=5,
            skipped_items=5,
        )


def test_deterministic_assessment():

    findings = [
        make_finding(),
        make_bandit_finding(),
        make_finding(line=20),
    ]

    engine = SecurityScoringEngine()

    first = engine.assess(
        findings,
        make_complete_coverage(),
    )

    second = engine.assess(
        list(reversed(findings)),
        list(reversed(make_complete_coverage())),
    )

    assert first.model_dump() == second.model_dump()


def test_observed_risk_preserved_when_unavailable():

    result = SecurityScoringEngine().assess(
        [
            make_finding(
                severity=FindingSeverity.CRITICAL,
            )
        ],
        [],
    )

    assert result.score is None

    assert (
        result.risk_level
        == SecurityRiskLevel.CRITICAL
    )


def test_strongest_duplicate_penalty():

    first = make_finding(
        confidence=FindingConfidence.LOW,
    )

    second = make_bandit_finding(
        severity=FindingSeverity.HIGH,
        confidence=FindingConfidence.HIGH,
    )

    result = SecurityScoringEngine().assess(
        [first, second],
        make_complete_coverage(),
    )

    assert result.unique_findings == 1
    assert result.total_penalty == 20