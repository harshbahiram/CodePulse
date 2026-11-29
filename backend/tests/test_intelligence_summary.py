from unittest.mock import Mock

import pytest

from app.services.intelligence_service import (
    RepositoryIntelligenceService
)

from app.schemas.intelligence import (
    AnalysisStatus,
    AnalyzerResult,
    AnalysisWarning
)

from app.schemas.intelligence_report import (
    IntelligenceAnalyzerReports,
    IntelligenceSummary
)


@pytest.fixture
def service():

    return RepositoryIntelligenceService(
        Mock()
    )


def make_reports(
    status=AnalysisStatus.SUCCESS,
    warnings=None
):

    names = [
        "language",
        "framework",
        "dependency",
        "structure",
        "entry_point",
        "python_ast",
        "python_symbols",
        "dependency_graph"
    ]

    return IntelligenceAnalyzerReports(
        **{
            name: AnalyzerResult(
                analyzer_name=name,
                status=status,
                warnings=warnings or [],
                error_message=(
                    "Analyzer failed"
                    if status == AnalysisStatus.FAILED
                    else None
                )
            )
            for name in names
        }
    )


def make_context_result():

    result = Mock()

    result.warnings = []

    result.context.tree.truncated = False

    result.statistics.skipped_files = 0

    result.statistics.failed_files = 0

    return result


def test_successful_summary(service):

    reports = make_reports()

    summary = service._calculate_summary(
        reports,
        []
    )

    assert summary.total_analyzers == 8

    assert summary.successful_analyzers == 8

    assert summary.failed_analyzers == 0


def test_duplicate_warning_deduplication(service):

    warning = AnalysisWarning(
        code="TEST_WARNING",
        message="Example warning"
    )

    reports = make_reports(
        AnalysisStatus.PARTIAL,
        [warning]
    )

    summary = service._calculate_summary(
        reports,
        [warning]
    )

    assert summary.total_warnings == 1


def test_successful_overall_status(service):

    summary = service._calculate_summary(
        make_reports(),
        []
    )

    status = service._determine_status(
        summary,
        make_context_result()
    )

    assert status == AnalysisStatus.SUCCESS


def test_partial_overall_status(service):

    summary = service._calculate_summary(
        make_reports(AnalysisStatus.PARTIAL),
        []
    )

    status = service._determine_status(
        summary,
        make_context_result()
    )

    assert status == AnalysisStatus.PARTIAL


def test_failed_overall_status(service):

    summary = service._calculate_summary(
        make_reports(AnalysisStatus.FAILED),
        []
    )

    status = service._determine_status(
        summary,
        make_context_result()
    )

    assert status == AnalysisStatus.FAILED


def test_skipped_files_produce_partial_status(service):

    summary = service._calculate_summary(
        make_reports(),
        []
    )

    context_result = make_context_result()

    context_result.statistics.skipped_files = 5

    status = service._determine_status(
        summary,
        context_result
    )

    assert status == AnalysisStatus.PARTIAL


def test_truncated_tree_produces_partial_status(service):

    summary = service._calculate_summary(
        make_reports(),
        []
    )

    context_result = make_context_result()

    context_result.context.tree.truncated = True

    status = service._determine_status(
        summary,
        context_result
    )

    assert status == AnalysisStatus.PARTIAL