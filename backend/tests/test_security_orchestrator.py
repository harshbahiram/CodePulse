from unittest.mock import Mock

from pydantic import BaseModel, Field

from app.analyzers.security.orchestrator import (
    SecurityAnalysisOrchestrator,
)

from app.schemas.intelligence import (
    AnalyzerResult,
    AnalysisStatus,
)

from app.schemas.security import (
    SecurityFinding,
    SecurityScannerType,
)

from app.schemas.security_assessment import (
    SecurityAssessmentStatus,
    SecurityRiskLevel,
)

from test_code_quality_analyzer import make_context

from test_security_deduplication import (
    make_finding,
    make_bandit_finding,
)


class SyntheticScannerResult(AnalyzerResult):

    statistics: object

    findings: list[SecurityFinding] = Field(
        default_factory=list
    )

    tree_truncated: bool = False

    findings_truncated: bool = False

    scan_limit_reached: bool = False


class SyntheticScannerStatistics(BaseModel):

    total_candidate_files: int

    analyzed_files: int

    scanned_files: int

    skipped_files: int

    failed_files: int

    total_dependencies: int

    scanned_dependencies: int

    skipped_dependencies: int

    failed_dependencies: int


def make_scanner(
    name,
    *,
    findings=None,
    total=1,
    analyzed=1,
    skipped=0,
    failed=0,
    status=AnalysisStatus.SUCCESS,
):

    scanner = Mock()

    scanner.name = name

    statistics = SyntheticScannerStatistics(
        total_candidate_files=total,
        analyzed_files=analyzed,
        scanned_files=analyzed,
        skipped_files=skipped,
        failed_files=failed,
        total_dependencies=total,
        scanned_dependencies=analyzed,
        skipped_dependencies=skipped,
        failed_dependencies=failed,
    )

    scanner.analyze.return_value = (
        SyntheticScannerResult(
            analyzer_name=name,
            status=status,
            statistics=statistics,
            findings=findings or [],
            error_message=(
                "Synthetic scanner failure"
                if status == AnalysisStatus.FAILED
                else None
            ),
        )
    )

    return scanner


def make_orchestrator(
    custom_ast=None,
    secrets=None,
    bandit=None,
    dependencies=None,
):

    return SecurityAnalysisOrchestrator(
        custom_ast=(
            custom_ast
            if custom_ast is not None
            else make_scanner("custom_ast")
        ),
        secret_scanner=(
            secrets
            if secrets is not None
            else make_scanner("secrets")
        ),
        bandit_scanner=(
            bandit
            if bandit is not None
            else make_scanner("bandit")
        ),
        dependency_scanner=(
            dependencies
            if dependencies is not None
            else make_scanner("dependencies")
        ),
    )


def test_successful_pipeline():

    context = make_context({
        "main.py": "print('hello')"
    })

    result = make_orchestrator().analyze(
        context
    )

    assert result.status == AnalysisStatus.SUCCESS
    assert result.assessment.score == 100
    assert result.findings == []


def test_all_scanners_receive_same_context():

    context = make_context({
        "main.py": "print('hello')"
    })

    orchestrator = make_orchestrator()

    orchestrator.analyze(context)

    for scanner in [
        orchestrator.custom_ast,
        orchestrator.secret_scanner,
        orchestrator.bandit_scanner,
        orchestrator.dependency_scanner,
    ]:

        scanner.analyze.assert_called_once_with(
            context
        )


def test_cross_scanner_deduplication():

    context = make_context({
        "main.py": "eval(expression)"
    })

    orchestrator = make_orchestrator(
        custom_ast=make_scanner(
            "custom_ast",
            findings=[make_finding()],
        ),
        bandit=make_scanner(
            "bandit",
            findings=[make_bandit_finding()],
        ),
    )

    result = orchestrator.analyze(context)

    assert len(result.findings) == 1
    assert len(result.finding_groups) == 1

    assert result.assessment.original_findings == 2
    assert result.assessment.duplicate_findings == 1
    assert result.assessment.score == 80


def test_scanner_exception_isolated():

    context = make_context({
        "main.py": "print('hello')"
    })

    bandit = make_scanner("bandit")

    bandit.analyze.side_effect = RuntimeError(
        "SYNTHETIC_PRIVATE_EXCEPTION"
    )

    result = make_orchestrator(
        bandit=bandit
    ).analyze(context)

    assert result.status == AnalysisStatus.PARTIAL

    assert result.scanners.bandit.status == (
        AnalysisStatus.FAILED
    )

    assert result.assessment.status == (
        SecurityAssessmentStatus.PROVISIONAL
    )

    assert all(
        "SYNTHETIC_PRIVATE_EXCEPTION"
        not in warning.message
        for warning in result.warnings
    )


def test_partial_scanner_coverage():

    context = make_context({
        "main.py": "print('hello')"
    })

    bandit = make_scanner(
        "bandit",
        total=2,
        analyzed=1,
        skipped=1,
        status=AnalysisStatus.PARTIAL,
    )

    result = make_orchestrator(
        bandit=bandit
    ).analyze(context)

    assert result.status == AnalysisStatus.PARTIAL
    assert result.assessment.coverage_percentage == 87.5

    assert result.assessment.risk_level == (
        SecurityRiskLevel.UNKNOWN
    )


def test_retrieval_incomplete():

    context = make_context({
        "main.py": "print('hello')"
    })

    result = make_orchestrator().analyze(
        context,
        retrieval_incomplete=True,
    )

    assert result.status == AnalysisStatus.PARTIAL

    assert result.assessment.status == (
        SecurityAssessmentStatus.PROVISIONAL
    )


def test_truncated_repository():

    context = make_context(
        {"main.py": "print('hello')"},
        truncated=True,
    )

    result = make_orchestrator().analyze(context)

    assert result.status == AnalysisStatus.PARTIAL


def test_all_scanners_fail():

    context = make_context({
        "main.py": "print('hello')"
    })

    orchestrator = make_orchestrator()

    for scanner in [
        orchestrator.custom_ast,
        orchestrator.secret_scanner,
        orchestrator.bandit_scanner,
        orchestrator.dependency_scanner,
    ]:

        scanner.analyze.side_effect = RuntimeError(
            "Synthetic failure"
        )

    result = orchestrator.analyze(context)

    assert result.status == AnalysisStatus.FAILED
    assert result.assessment.score is None

    assert result.assessment.status == (
        SecurityAssessmentStatus.UNAVAILABLE
    )


def test_no_applicable_dependencies():

    context = make_context({
        "main.py": "print('hello')"
    })

    dependencies = make_scanner(
        "dependencies",
        total=0,
        analyzed=0,
        status=AnalysisStatus.SKIPPED,
    )

    result = make_orchestrator(
        dependencies=dependencies
    ).analyze(context)

    coverage = next(
        item
        for item in result.assessment.scanner_coverage
        if item.scanner == SecurityScannerType.OSV
    )

    assert coverage.applicable is False
    assert result.status == AnalysisStatus.SUCCESS


def test_findings_preserved_after_scanner_failure():

    context = make_context({
        "main.py": "eval(expression)"
    })

    custom_ast = make_scanner(
        "custom_ast",
        findings=[make_finding()],
    )

    bandit = make_scanner("bandit")

    bandit.analyze.side_effect = RuntimeError(
        "Synthetic failure"
    )

    result = make_orchestrator(
        custom_ast=custom_ast,
        bandit=bandit,
    ).analyze(context)

    assert len(result.findings) == 1
    assert result.assessment.score == 80

    assert result.assessment.risk_level == (
        SecurityRiskLevel.HIGH
    )


def test_wrong_scanner_attribution_rejected():

    context = make_context({
        "main.py": "eval(expression)"
    })

    bandit = make_scanner(
        "bandit",
        findings=[make_finding()],
    )

    result = make_orchestrator(
        bandit=bandit
    ).analyze(context)

    assert result.scanners.bandit.status == (
        AnalysisStatus.FAILED
    )

    assert result.findings == []


def test_findings_truncated(monkeypatch):

    monkeypatch.setattr(
        "app.analyzers.security.orchestrator."
        "MAX_SECURITY_FINDINGS",
        1,
    )

    context = make_context({
        "main.py": "eval(expression)"
    })

    custom_ast = make_scanner(
        "custom_ast",
        findings=[
            make_finding(line=1),
            make_finding(line=2),
        ],
    )

    result = make_orchestrator(
        custom_ast=custom_ast
    ).analyze(context)

    assert result.findings_truncated is True
    assert len(result.findings) == 1

    assert result.assessment.unique_findings == 1

    assert result.status == AnalysisStatus.PARTIAL