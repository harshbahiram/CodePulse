import ast

from unittest.mock import Mock

import pytest

from app.analyzers.python_ast_analyzer import (
    PythonASTAnalyzer
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus
)

from app.schemas.python_ast import (
    PythonParseStatus
)

from app.schemas.repository_tree import (
    RepositoryTreeEntry
)

from app.schemas.repository_file import (
    RepositoryFileContent
)


@pytest.fixture
def analyzer():

    return PythonASTAnalyzer()


def make_context(files, truncated=False):

    context = Mock(spec=RepositoryContext)

    context.tree = Mock()

    context.tree.entries = []

    context.tree.truncated = truncated

    context.file_contents = {}

    for path, content in files.items():

        size = (
            len(content.encode("utf-8"))
            if content is not None
            else 100
        )

        context.tree.entries.append(
            RepositoryTreeEntry(
                path=path,
                mode="100644",
                type="blob",
                sha="a" * 40,
                size=size
            )
        )

        if content is not None:

            context.file_contents[path] = (
                RepositoryFileContent(
                    path=path,
                    sha="a" * 40,
                    commit_sha="b" * 40,
                    size=size,
                    content=content
                )
            )

    return context


def test_successful_analysis(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": "x = 1"
        })
    )

    assert result.status == AnalysisStatus.SUCCESS

    assert result.statistics.parsed_files == 1


def test_multiple_python_files(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": "x = 1",
            "utils.py": "y = 2"
        })
    )

    assert result.statistics.total_python_files == 2

    assert result.statistics.parsed_files == 2


def test_non_python_files(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": "x = 1",
            "index.js": "const x = 1;",
            "README.md": "# Example"
        })
    )

    assert result.statistics.total_python_files == 1


def test_python_stub_files(analyzer):

    result = analyzer.analyze(
        make_context({
            "types.pyi": "def greet() -> str: ..."
        })
    )

    assert result.statistics.parsed_files == 1


def test_ignored_directories(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": "x = 1",
            ".venv/lib/example.py": "x = 2",
            "__pycache__/example.py": "x = 3"
        })
    )

    assert result.statistics.total_python_files == 1


def test_test_files_are_included(analyzer):

    result = analyzer.analyze(
        make_context({
            "tests/test_main.py": (
                "def test_example():\n"
                "    assert True"
            )
        })
    )

    assert result.statistics.parsed_files == 1


def test_missing_content(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": None
        })
    )

    assert result.statistics.skipped_files == 1

    assert result.status == AnalysisStatus.PARTIAL

    assert result.files[0].skip_reason == (
        "content_unavailable"
    )


def test_syntax_error(analyzer):

    result = analyzer.analyze(
        make_context({
            "broken.py": "def broken("
        })
    )

    assert result.statistics.failed_files == 1

    assert result.files[0].status == (
        PythonParseStatus.FAILED
    )

    assert result.files[0].error.code == (
        "PYTHON_SYNTAX_ERROR"
    )


def test_failure_does_not_stop_analysis(analyzer):

    result = analyzer.analyze(
        make_context({
            "broken.py": "def broken(",
            "valid.py": "x = 1"
        })
    )

    assert result.statistics.failed_files == 1

    assert result.statistics.parsed_files == 1


def test_repository_line_statistics(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": "x = 1\n\n",
            "utils.py": "y = 2"
        })
    )

    assert result.statistics.total_lines == 3

    assert result.statistics.total_blank_lines == 1

    assert result.statistics.total_non_empty_lines == 2


def test_aggregated_node_counts(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": "x = 1",
            "utils.py": "y = 2"
        })
    )

    assert result.statistics.node_counts[
        "Assign"
    ] == 2

    assert result.statistics.node_counts[
        "Module"
    ] == 2


def test_reusable_ast_objects(analyzer):

    report, parsed_files = (
        analyzer.analyze_with_trees(
            make_context({
                "main.py": "x = 1"
            })
        )
    )

    assert report.statistics.parsed_files == 1

    assert isinstance(
        parsed_files["main.py"].tree,
        ast.Module
    )


def test_failed_file_has_no_ast(analyzer):

    report, parsed_files = (
        analyzer.analyze_with_trees(
            make_context({
                "broken.py": "def broken("
            })
        )
    )

    assert report.statistics.failed_files == 1

    assert parsed_files == {}


def test_truncated_tree(analyzer):

    result = analyzer.analyze(
        make_context(
            {"main.py": "x = 1"},
            truncated=True
        )
    )

    assert result.tree_truncated is True

    assert result.status == AnalysisStatus.PARTIAL


def test_parsing_limit(
    analyzer,
    monkeypatch
):

    monkeypatch.setattr(
        "app.analyzers.python_ast_analyzer.MAX_PARSED_FILES",
        1
    )

    result = analyzer.analyze(
        make_context({
            "a.py": "x = 1",
            "b.py": "y = 2"
        })
    )

    assert result.statistics.parsed_files == 1

    assert result.statistics.skipped_files == 1

    assert result.parsing_limit_reached is True


def test_failed_attempt_counts_towards_limit(
    analyzer,
    monkeypatch
):

    monkeypatch.setattr(
        "app.analyzers.python_ast_analyzer.MAX_PARSED_FILES",
        1
    )

    result = analyzer.analyze(
        make_context({
            "a.py": "def broken(",
            "b.py": "x = 1"
        })
    )

    assert result.statistics.failed_files == 1

    assert result.statistics.skipped_files == 1


def test_empty_repository(analyzer):

    result = analyzer.analyze(
        make_context({})
    )

    assert result.statistics.total_python_files == 0

    assert result.statistics.total_ast_nodes == 0

    assert result.status == AnalysisStatus.SUCCESS


def test_statistics_consistency(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": "x = 1",
            "broken.py": "def broken(",
            "missing.py": None
        })
    )

    stats = result.statistics

    assert (
        stats.parsed_files
        + stats.failed_files
        + stats.skipped_files
        == stats.total_python_files
    )

    assert (
        sum(stats.node_counts.values())
        == stats.total_ast_nodes
    )

    assert (
        stats.total_non_empty_lines
        + stats.total_blank_lines
        == stats.total_lines
    )


def test_json_serialization(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": "x = 1"
        })
    )

    serialized = result.model_dump_json()

    assert "total_ast_nodes" in serialized


def test_deterministic_results(analyzer):

    files = {
        "main.py": "x = 1",
        "utils.py": "y = 2"
    }

    first = analyzer.analyze(
        make_context(files)
    )

    second = analyzer.analyze(
        make_context(
            dict(reversed(list(files.items())))
        )
    )

    assert first.model_dump() == second.model_dump()