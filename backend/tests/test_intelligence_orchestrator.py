from unittest.mock import Mock

import pytest

from app.analyzers.intelligence_orchestrator import (
    IntelligenceOrchestrator
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalyzerResult,
    AnalysisStatus
)


def make_result(
    name,
    status=AnalysisStatus.SUCCESS
):

    return AnalyzerResult(
        analyzer_name=name,
        status=status
    )


@pytest.fixture
def context():

    return Mock(spec=RepositoryContext)


@pytest.fixture
def orchestrator():

    instance = IntelligenceOrchestrator()

    analyzer_names = [
        "language_analyzer",
        "framework_analyzer",
        "dependency_analyzer",
        "structure_analyzer",
        "entry_point_analyzer",
        "ast_analyzer",
        "symbol_analyzer",
        "graph_analyzer"
    ]

    for name in analyzer_names:

        analyzer = Mock()

        analyzer.name = name

        analyzer.analyze.return_value = (
            make_result(name)
        )

        setattr(instance, name, analyzer)

    instance.ast_analyzer.analyze_with_trees.return_value = (
        make_result("ast_analyzer"),
        {}
    )

    instance.symbol_analyzer.analyze_parsed.return_value = (
        make_result("symbol_analyzer")
    )

    instance.graph_analyzer.analyze_symbols.return_value = (
        make_result("graph_analyzer")
    )

    return instance


def test_successful_orchestration(
    orchestrator,
    context
):

    result = orchestrator.analyze(context)

    assert result.language.status == (
        AnalysisStatus.SUCCESS
    )

    assert result.dependency_graph.status == (
        AnalysisStatus.SUCCESS
    )


def test_independent_analyzer_failure(
    orchestrator,
    context
):

    orchestrator.framework_analyzer.analyze.side_effect = (
        RuntimeError("Unexpected error")
    )

    result = orchestrator.analyze(context)

    assert result.framework.status == (
        AnalysisStatus.FAILED
    )

    assert result.language.status == (
        AnalysisStatus.SUCCESS
    )

    assert result.dependency_graph.status == (
        AnalysisStatus.SUCCESS
    )


def test_ast_failure(
    orchestrator,
    context
):

    orchestrator.ast_analyzer.analyze_with_trees.side_effect = (
        RuntimeError("AST failure")
    )

    result = orchestrator.analyze(context)

    assert result.python_ast.status == (
        AnalysisStatus.FAILED
    )

    assert result.python_symbols.status == (
        AnalysisStatus.SKIPPED
    )

    assert result.dependency_graph.status == (
        AnalysisStatus.SKIPPED
    )

    orchestrator.symbol_analyzer.analyze_parsed.assert_not_called()

    orchestrator.graph_analyzer.analyze_symbols.assert_not_called()


def test_symbol_failure(
    orchestrator,
    context
):

    orchestrator.symbol_analyzer.analyze_parsed.side_effect = (
        RuntimeError("Symbol failure")
    )

    result = orchestrator.analyze(context)

    assert result.python_symbols.status == (
        AnalysisStatus.FAILED
    )

    assert result.dependency_graph.status == (
        AnalysisStatus.SKIPPED
    )


def test_graph_failure(
    orchestrator,
    context
):

    orchestrator.graph_analyzer.analyze_symbols.side_effect = (
        RuntimeError("Graph failure")
    )

    result = orchestrator.analyze(context)

    assert result.python_symbols.status == (
        AnalysisStatus.SUCCESS
    )

    assert result.dependency_graph.status == (
        AnalysisStatus.FAILED
    )


def test_ast_parsed_once(
    orchestrator,
    context
):

    orchestrator.analyze(context)

    orchestrator.ast_analyzer.analyze_with_trees.assert_called_once_with(
        context
    )

    orchestrator.ast_analyzer.analyze.assert_not_called()


def test_parsed_tree_reuse(
    orchestrator,
    context
):

    ast_report = make_result(
        "ast_analyzer"
    )

    parsed_files = {"main.py": object()}

    orchestrator.ast_analyzer.analyze_with_trees.return_value = (
        ast_report,
        parsed_files
    )

    orchestrator.analyze(context)

    orchestrator.symbol_analyzer.analyze_parsed.assert_called_once_with(
        ast_report,
        parsed_files
    )


def test_symbol_report_reuse(
    orchestrator,
    context
):

    symbol_report = make_result(
        "symbol_analyzer"
    )

    orchestrator.symbol_analyzer.analyze_parsed.return_value = (
        symbol_report
    )

    orchestrator.analyze(context)

    orchestrator.graph_analyzer.analyze_symbols.assert_called_once_with(
        context,
        symbol_report
    )


def test_partial_ast_continues(
    orchestrator,
    context
):

    orchestrator.ast_analyzer.analyze_with_trees.return_value = (
        make_result(
            "ast_analyzer",
            AnalysisStatus.PARTIAL
        ),
        {}
    )

    result = orchestrator.analyze(context)

    assert result.python_ast.status == (
        AnalysisStatus.PARTIAL
    )

    orchestrator.symbol_analyzer.analyze_parsed.assert_called_once()


def test_exception_message_not_exposed(
    orchestrator,
    context
):

    orchestrator.framework_analyzer.analyze.side_effect = (
        RuntimeError("private-secret-token")
    )

    result = orchestrator.analyze(context)

    assert "private-secret-token" not in (
        result.model_dump_json()
    )


def test_all_eight_reports(
    orchestrator,
    context
):

    result = orchestrator.analyze(context)

    assert len(result.model_dump()) == 8


def test_subclass_serialization(
    orchestrator,
    context
):

    class ExtendedResult(AnalyzerResult):

        total_files: int

    orchestrator.language_analyzer.analyze.return_value = (
        ExtendedResult(
            analyzer_name="language_analyzer",
            status=AnalysisStatus.SUCCESS,
            total_files=25
        )
    )

    result = orchestrator.analyze(context)

    assert result.model_dump()["language"]["total_files"] == 25