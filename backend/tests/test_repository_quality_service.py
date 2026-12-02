from unittest.mock import Mock

import pytest

from app.services.repository_quality_service import (
    RepositoryQualityService
)

from app.schemas.intelligence import (
    AnalysisStatus,
    AnalysisWarning
)

from app.schemas.code_quality import (
    CodeQualityAnalysisResult
)

from app.schemas.quality_metrics import (
    QualityAssessment,
    QualityScoreStatus,
    QualityGrade,
    QualityDimensionScores
)


def make_analysis(
    status=AnalysisStatus.SUCCESS,
    warnings=None
):

    return CodeQualityAnalysisResult(
        analyzer_name="code_quality_analyzer",

        status=status,

        warnings=warnings or [],

        error_message=(
            "Analysis failed"

            if status == AnalysisStatus.FAILED

            else None
        )
    )


def make_assessment():

    return QualityAssessment(
        status=QualityScoreStatus.COMPLETE,

        score=100,

        grade=QualityGrade.A,

        dimensions=QualityDimensionScores(
            complexity=100,
            maintainability=100,
            duplication=100,
            code_hygiene=100,
            error_handling=100
        ),

        analysis_coverage=100
    )

def test_merge_warnings():

    first = AnalysisWarning(
        code="FIRST",
        message="First warning"
    )

    second = AnalysisWarning(
        code="SECOND",
        message="Second warning"
    )

    result = RepositoryQualityService._merge_warnings(
        [first],
        [second]
    )

    assert result == [first, second]


def test_duplicate_warnings_removed():

    warning = AnalysisWarning(
        code="TEST",
        message="Test warning"
    )

    result = RepositoryQualityService._merge_warnings(
        [warning],
        [warning]
    )

    assert len(result) == 1


def test_different_file_warnings_retained():

    first = AnalysisWarning(
        code="TEST",
        message="Test warning",
        file_path="a.py"
    )

    second = AnalysisWarning(
        code="TEST",
        message="Test warning",
        file_path="b.py"
    )

    result = RepositoryQualityService._merge_warnings(
        [first],
        [second]
    )

    assert len(result) == 2


def test_warning_limit():

    from app.core.quality_policy import MAX_RULE_WARNINGS

    warnings = [
        AnalysisWarning(
            code="TEST",
            message=f"Warning {index}"
        )

        for index in range(
            MAX_RULE_WARNINGS + 10
        )
    ]

    result = RepositoryQualityService._merge_warnings(
        warnings
    )

    assert len(result) == MAX_RULE_WARNINGS

    assert result[-1].code == (
        "QUALITY_REPORT_WARNINGS_TRUNCATED"
    )

@pytest.mark.parametrize(
    "status",
    [
        AnalysisStatus.SUCCESS,
        AnalysisStatus.PARTIAL,
        AnalysisStatus.FAILED,
        AnalysisStatus.SKIPPED
    ]
)
def test_analysis_status_preserved(status):

    result = RepositoryQualityService._determine_status(
        make_analysis(status),

        [],

        tree_truncated=False,

        retrieval_incomplete=False
    )

    assert result == status


def test_tree_truncation_status():

    result = RepositoryQualityService._determine_status(
        make_analysis(),

        [],

        tree_truncated=True,

        retrieval_incomplete=False
    )

    assert result == AnalysisStatus.PARTIAL


def test_incomplete_retrieval_status():

    result = RepositoryQualityService._determine_status(
        make_analysis(),

        [],

        tree_truncated=False,

        retrieval_incomplete=True
    )

    assert result == AnalysisStatus.PARTIAL


def test_warning_status():

    result = RepositoryQualityService._determine_status(
        make_analysis(),

        [
            AnalysisWarning(
                code="TEST",
                message="Test warning"
            )
        ],

        tree_truncated=False,

        retrieval_incomplete=False
    )

    assert result == AnalysisStatus.PARTIAL

def test_complete_assessment_preserved():

    analysis = make_analysis()

    analysis.quality_assessment = make_assessment()

    RepositoryQualityService._apply_retrieval_limitations(
        analysis,

        tree_truncated=False,

        retrieval_incomplete=False
    )

    assert analysis.quality_assessment.status == (
        QualityScoreStatus.COMPLETE
    )


def test_incomplete_retrieval_provisional_score():

    analysis = make_analysis()

    analysis.quality_assessment = make_assessment()

    RepositoryQualityService._apply_retrieval_limitations(
        analysis,

        tree_truncated=False,

        retrieval_incomplete=True
    )

    assert analysis.quality_assessment.status == (
        QualityScoreStatus.PROVISIONAL
    )

    assert analysis.quality_assessment.score == 100

    assert analysis.quality_assessment.reasons


def test_truncated_tree_provisional_score():

    analysis = make_analysis()

    analysis.quality_assessment = make_assessment()

    RepositoryQualityService._apply_retrieval_limitations(
        analysis,

        tree_truncated=True,

        retrieval_incomplete=False
    )

    assert analysis.quality_assessment.status == (
        QualityScoreStatus.PROVISIONAL
    )


def test_unavailable_assessment_preserved():

    analysis = make_analysis()

    analysis.quality_assessment = QualityAssessment(
        status=QualityScoreStatus.UNAVAILABLE
    )

    RepositoryQualityService._apply_retrieval_limitations(
        analysis,

        tree_truncated=True,

        retrieval_incomplete=True
    )

    assert analysis.quality_assessment.status == (
        QualityScoreStatus.UNAVAILABLE
    )

    assert analysis.quality_assessment.score is None

def test_analyzer_failure_is_sanitized():

    service = RepositoryQualityService(
        Mock()
    )

    service.analyzer = Mock()

    service.analyzer.name = (
        "code_quality_analyzer"
    )

    service.analyzer.analyze.side_effect = (
        RuntimeError("sensitive internal information")
    )

    result = service._run_analysis(
        Mock()
    )

    assert result.status == AnalysisStatus.FAILED

    assert result.error_message == (
        "Repository quality analysis failed"
    )

    assert (
        "sensitive internal information"
        not in result.model_dump_json()
    )


def test_repository_retrieval_failure_propagates():

    service = RepositoryQualityService(
        Mock()
    )

    service.context_service = Mock()

    service.context_service.build_context.side_effect = (
        RuntimeError("Repository retrieval failed")
    )

    with pytest.raises(RuntimeError):

        service.analyze_repository(
            "https://github.com/example/project"
        )

from test_code_quality_analyzer import make_context

from app.services.repository_context_service import (
    ContextBuildResult
)

from app.schemas.intelligence_report import (
    ContentRetrievalStatistics
)


def test_complete_quality_service():

    source = (
        "def add(a, b):\n"
        "    return a + b"
    )

    context = make_context({
        "main.py": source
    })

    retrieval = ContentRetrievalStatistics(
        eligible_files=1,
        attempted_files=1,
        downloaded_files=1,
        failed_files=0,
        skipped_files=0,
        downloaded_bytes=len(
            source.encode("utf-8")
        ),
        limit_reached=False
    )

    service = RepositoryQualityService(
        Mock()
    )

    service.context_service = Mock()

    service.context_service.build_context.return_value = (
        ContextBuildResult(
            context=context,

            statistics=retrieval,

            warnings=[]
        )
    )

    report = service.analyze_repository(
        "https://github.com/example/project"
    )

    assert report.status == AnalysisStatus.SUCCESS

    assert report.analysis.statistics.total_rules == 15

    assert report.analysis.metrics.total_functions == 1

    assert report.analysis.quality_assessment.score == 100

    assert report.snapshot == context.snapshot

    assert report.duration_ms >= 0

    service.context_service.build_context.assert_called_once_with(
        "https://github.com/example/project",
        None
    )

