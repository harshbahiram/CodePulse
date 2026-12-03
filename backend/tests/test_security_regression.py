import pytest

from app.metrics.security_scoring import (
    SecurityScoringEngine,
)

from app.schemas.finding import (
    FindingSeverity,
    FindingConfidence,
)

from app.schemas.security import SecurityScannerType

from app.schemas.intelligence import AnalysisStatus

from app.schemas.security_assessment import (
    ScannerCoverage,
    SecurityAssessmentStatus,
    SecurityRiskLevel,
)

from app.rules.security.default_registry import (
    create_default_security_registry,
)

from test_security_deduplication import (
    make_finding,
    make_bandit_finding,
)

from test_security_scoring import (
    make_complete_coverage,
)


def test_missing_scanner_reduces_coverage():

    coverage = [
        item
        for item in make_complete_coverage()
        if item.scanner != SecurityScannerType.OSV
    ]

    result = SecurityScoringEngine().assess(
        [],
        coverage,
    )

    assert result.coverage_percentage == 75

    assert result.status == (
        SecurityAssessmentStatus.PROVISIONAL
    )


def test_two_missing_scanners():

    coverage = [
        item
        for item in make_complete_coverage()
        if item.scanner in {
            SecurityScannerType.CUSTOM_AST,
            SecurityScannerType.SECRET_SCANNER,
        }
    ]

    result = SecurityScoringEngine().assess(
        [],
        coverage,
    )

    assert result.coverage_percentage == 50


def test_non_applicable_scanner_excluded():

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


def test_priority_penalty_matches_group_penalty():

    primary = make_finding(
        severity=FindingSeverity.HIGH,
        confidence=FindingConfidence.LOW,
    )

    supporting = make_bandit_finding(
        severity=FindingSeverity.MEDIUM,
        confidence=FindingConfidence.HIGH,
    )

    result = SecurityScoringEngine().assess(
        [primary, supporting],
        make_complete_coverage(),
    )

    assert result.unique_findings == 1

    assert result.total_penalty == (
        result.priority_findings[0].penalty
    )


def test_strongest_group_penalty_preserved():

    primary = make_finding(
        severity=FindingSeverity.MEDIUM,
        confidence=FindingConfidence.LOW,
    )

    supporting = make_bandit_finding(
        severity=FindingSeverity.LOW,
        confidence=FindingConfidence.HIGH,
    )

    result = SecurityScoringEngine().assess(
        [primary, supporting],
        make_complete_coverage(),
    )

    assert result.unique_findings == 1

    assert result.total_penalty == 4

    assert result.priority_findings[0].penalty == 4


def test_critical_findings_prioritized():

    critical = make_finding(
        severity=FindingSeverity.CRITICAL,
        confidence=FindingConfidence.LOW,
        line=20,
    )

    high = make_finding(
        severity=FindingSeverity.HIGH,
        confidence=FindingConfidence.HIGH,
        line=10,
    )

    result = SecurityScoringEngine().assess(
        [high, critical],
        make_complete_coverage(),
    )

    assert result.priority_findings[0].severity == (
        FindingSeverity.CRITICAL
    )

    assert result.risk_level == (
        SecurityRiskLevel.CRITICAL
    )


def test_unavailable_score_not_reported_as_safe():

    result = SecurityScoringEngine().assess(
        [],
        [],
    )

    assert result.score is None

    assert result.grade is None

    assert result.risk_level == (
        SecurityRiskLevel.UNKNOWN
    )


def test_incomplete_clean_scan_not_minimal_risk():

    result = SecurityScoringEngine().assess(
        [],
        make_complete_coverage(),
        retrieval_incomplete=True,
    )

    assert result.status == (
        SecurityAssessmentStatus.PROVISIONAL
    )

    assert result.risk_level == (
        SecurityRiskLevel.UNKNOWN
    )


@pytest.mark.parametrize(
    "severity, confidence",
    [
        (
            FindingSeverity.CRITICAL,
            FindingConfidence.LOW,
        ),
        (
            FindingSeverity.HIGH,
            FindingConfidence.MEDIUM,
        ),
        (
            FindingSeverity.MEDIUM,
            FindingConfidence.HIGH,
        ),
    ],
)
def test_score_monotonicity(severity, confidence):

    engine = SecurityScoringEngine()

    first = make_finding(
        severity=severity,
        confidence=confidence,
        line=10,
    )

    second = make_finding(
        severity=severity,
        confidence=confidence,
        line=20,
    )

    initial = engine.assess(
        [first],
        make_complete_coverage(),
    )

    updated = engine.assess(
        [first, second],
        make_complete_coverage(),
    )

    assert updated.score <= initial.score


def test_security_rule_count_unchanged():

    registry = create_default_security_registry()

    assert registry.total_rules == 23


def test_security_rule_ids_unique():

    registry = create_default_security_registry()

    rule_ids = [
        rule.metadata.rule_id
        for rule in registry.get_all_rules()
    ]

    assert len(rule_ids) == len(set(rule_ids))