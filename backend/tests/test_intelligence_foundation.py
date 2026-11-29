import pytest

from pydantic import ValidationError

from app.analyzers.base import BaseAnalyzer

from app.schemas.intelligence import (
    AnalysisStatus,
    AnalysisWarning,
    AnalyzerResult,
    RepositoryContext
)


class DummyAnalyzer(BaseAnalyzer[AnalyzerResult]):

    @property
    def name(self) -> str:

        return "dummy_analyzer"

    def analyze(
        self,
        context: RepositoryContext
    ) -> AnalyzerResult:

        return AnalyzerResult(
            analyzer_name=self.name,
            status=AnalysisStatus.SUCCESS
        )


def test_successful_analyzer_result():

    result = AnalyzerResult(
        analyzer_name="language_analyzer",
        status=AnalysisStatus.SUCCESS
    )

    assert result.analyzer_name == "language_analyzer"

    assert result.status == AnalysisStatus.SUCCESS

    assert result.warnings == []

    assert result.error_message is None


def test_partial_analysis():

    result = AnalyzerResult(
        analyzer_name="framework_analyzer",
        status=AnalysisStatus.PARTIAL,
        warnings=[
            AnalysisWarning(
                code="MISSING_CONTENT",
                message="Some source files were unavailable"
            )
        ]
    )

    assert result.status == AnalysisStatus.PARTIAL

    assert len(result.warnings) == 1


def test_failed_analysis():

    result = AnalyzerResult(
        analyzer_name="ast_analyzer",
        status=AnalysisStatus.FAILED,
        error_message="Unable to parse source files"
    )

    assert result.status == AnalysisStatus.FAILED

    assert result.error_message is not None


def test_failed_analysis_requires_error_message():

    with pytest.raises(ValidationError):

        AnalyzerResult(
            analyzer_name="ast_analyzer",
            status=AnalysisStatus.FAILED
        )


def test_successful_analysis_rejects_error_message():

    with pytest.raises(ValidationError):

        AnalyzerResult(
            analyzer_name="language_analyzer",
            status=AnalysisStatus.SUCCESS,
            error_message="Unexpected error"
        )


def test_invalid_analysis_status():

    with pytest.raises(ValidationError):

        AnalyzerResult(
            analyzer_name="test_analyzer",
            status="unknown"
        )


def test_warning_with_file_path():

    warning = AnalysisWarning(
        code="INVALID_SYNTAX",
        message="Unable to parse Python file",
        file_path="src/main.py"
    )

    assert warning.file_path == "src/main.py"


def test_base_analyzer_cannot_be_instantiated():

    with pytest.raises(TypeError):

        BaseAnalyzer()


def test_concrete_analyzer():

    analyzer = DummyAnalyzer()

    assert analyzer.name == "dummy_analyzer"

    assert isinstance(analyzer, BaseAnalyzer)


def test_independent_warning_lists():

    first = AnalyzerResult(
        analyzer_name="first",
        status=AnalysisStatus.SUCCESS
    )

    second = AnalyzerResult(
        analyzer_name="second",
        status=AnalysisStatus.SUCCESS
    )

    first.warnings.append(
        AnalysisWarning(
            code="TEST_WARNING",
            message="Test warning"
        )
    )

    assert len(first.warnings) == 1

    assert second.warnings == []