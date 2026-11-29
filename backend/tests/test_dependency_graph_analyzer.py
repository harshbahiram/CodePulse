from unittest.mock import Mock

import pytest

from app.analyzers.dependency_graph_analyzer import (
    DependencyGraphAnalyzer
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus
)

from app.schemas.repository_tree import (
    RepositoryTreeEntry
)

from app.schemas.repository_file import (
    RepositoryFileContent
)


@pytest.fixture
def analyzer():

    return DependencyGraphAnalyzer()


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


def test_internal_dependency(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": "import utils",
            "utils.py": "x = 1"
        })
    )

    assert result.statistics.total_nodes == 2

    assert result.statistics.total_edges == 1

    assert result.edges[0].source_path == "main.py"

    assert result.edges[0].target_path == "utils.py"


def test_duplicate_imports(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": "import utils\nimport utils",
            "utils.py": "x = 1"
        })
    )

    assert result.statistics.total_edges == 1

    assert result.edges[0].import_count == 2

    assert result.edges[0].line_numbers == [1, 2]


def test_standard_library_import(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": "import os"
        })
    )

    assert result.statistics.standard_library_imports == 1

    assert result.statistics.total_edges == 0


def test_external_import(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": "import fastapi"
        })
    )

    assert result.statistics.external_imports == 1


def test_relative_dependency(analyzer):

    result = analyzer.analyze(
        make_context({
            "app/main.py": "from . import utils",
            "app/utils.py": "x = 1"
        })
    )

    assert result.edges[0].target_path == "app/utils.py"


def test_incoming_outgoing_degrees(analyzer):

    result = analyzer.analyze(
        make_context({
            "a.py": "import b",
            "b.py": "import c",
            "c.py": "x = 1"
        })
    )

    nodes = {
        node.path: node
        for node in result.nodes
    }

    assert nodes["a.py"].outgoing_count == 1

    assert nodes["b.py"].incoming_count == 1

    assert nodes["b.py"].outgoing_count == 1

    assert nodes["c.py"].incoming_count == 1


def test_two_module_cycle(analyzer):

    result = analyzer.analyze(
        make_context({
            "a.py": "import b",
            "b.py": "import a"
        })
    )

    assert result.statistics.circular_groups == 1

    assert result.circular_dependencies[0].modules == [
        "a.py",
        "b.py"
    ]


def test_three_module_cycle(analyzer):

    result = analyzer.analyze(
        make_context({
            "a.py": "import b",
            "b.py": "import c",
            "c.py": "import a"
        })
    )

    assert result.circular_dependencies[0].modules == [
        "a.py",
        "b.py",
        "c.py"
    ]


def test_multiple_cycles(analyzer):

    result = analyzer.analyze(
        make_context({
            "a.py": "import b",
            "b.py": "import a",
            "c.py": "import d",
            "d.py": "import c"
        })
    )

    assert result.statistics.circular_groups == 2


def test_self_loop(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": "import main"
        })
    )

    assert result.statistics.circular_groups == 1

    assert result.circular_dependencies[0].modules == [
        "main.py"
    ]


def test_acyclic_graph(analyzer):

    result = analyzer.analyze(
        make_context({
            "a.py": "import b",
            "b.py": "import c",
            "c.py": "x = 1"
        })
    )

    assert result.circular_dependencies == []


def test_cycle_with_outgoing_edge(analyzer):

    result = analyzer.analyze(
        make_context({
            "a.py": "import b",
            "b.py": "import a\nimport c",
            "c.py": "x = 1"
        })
    )

    assert result.circular_dependencies[0].modules == [
        "a.py",
        "b.py"
    ]


def test_isolated_node(analyzer):

    result = analyzer.analyze(
        make_context({
            "a.py": "import b",
            "b.py": "x = 1",
            "c.py": "y = 2"
        })
    )

    assert result.statistics.isolated_nodes == 1


def test_missing_content_target(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": "import utils",
            "utils.py": None
        })
    )

    assert result.statistics.total_nodes == 2

    assert result.statistics.analyzed_nodes == 1

    assert result.statistics.total_edges == 1

    assert result.status == AnalysisStatus.PARTIAL


def test_ignored_directories(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": "x = 1",
            ".venv/lib/example.py": "x = 2"
        })
    )

    assert result.statistics.total_nodes == 1


def test_unresolved_import(analyzer):

    result = analyzer.analyze(
        make_context({
            "app/main.py": "from .missing import helper"
        })
    )

    assert result.statistics.unresolved_imports == 1

    assert result.status == AnalysisStatus.PARTIAL


def test_ambiguous_import(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": "import app.utils",
            "backend/app/utils.py": "x = 1",
            "src/app/utils.py": "x = 2"
        })
    )

    assert result.statistics.ambiguous_imports == 1

    assert result.statistics.total_edges == 0


def test_truncated_tree(analyzer):

    result = analyzer.analyze(
        make_context(
            {"main.py": "x = 1"},
            truncated=True
        )
    )

    assert result.tree_truncated

    assert result.status == AnalysisStatus.PARTIAL


def test_node_limit(analyzer, monkeypatch):

    monkeypatch.setattr(
        "app.analyzers.dependency_graph_analyzer.MAX_GRAPH_NODES",
        1
    )

    result = analyzer.analyze(
        make_context({
            "a.py": "x = 1",
            "b.py": "x = 2"
        })
    )

    assert result.statistics.total_nodes == 1

    assert result.graph_truncated


def test_edge_limit(analyzer, monkeypatch):

    monkeypatch.setattr(
        "app.analyzers.dependency_graph_analyzer.MAX_GRAPH_EDGES",
        1
    )

    result = analyzer.analyze(
        make_context({
            "a.py": "import b\nimport c",
            "b.py": "x = 1",
            "c.py": "x = 2"
        })
    )

    assert result.statistics.total_edges == 1

    assert result.graph_truncated


def test_import_limit(analyzer, monkeypatch):

    monkeypatch.setattr(
        "app.analyzers.dependency_graph_analyzer.MAX_IMPORT_RESOLUTIONS",
        1
    )

    result = analyzer.analyze(
        make_context({
            "main.py": "import os\nimport sys"
        })
    )

    assert result.statistics.total_imports == 1

    assert result.graph_truncated


def test_empty_repository(analyzer):

    result = analyzer.analyze(
        make_context({})
    )

    assert result.statistics.total_nodes == 0

    assert result.statistics.total_edges == 0

    assert result.statistics.average_outgoing_degree == 0


def test_reuse_symbol_report(analyzer):

    context = make_context({
        "main.py": "import utils",
        "utils.py": "x = 1"
    })

    symbols = analyzer.symbol_analyzer.analyze(
        context
    )

    result = analyzer.analyze_symbols(
        context,
        symbols
    )

    assert result.statistics.total_edges == 1


def test_statistics_consistency(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": (
                "import utils\n"
                "import os\n"
                "import fastapi"
            ),
            "utils.py": "x = 1"
        })
    )

    stats = result.statistics

    assert stats.total_imports == (
        stats.internal_imports
        + stats.external_imports
        + stats.standard_library_imports
        + stats.unresolved_imports
        + stats.ambiguous_imports
    )

    assert sum(
        node.incoming_count
        for node in result.nodes
    ) == stats.total_edges

    assert sum(
        node.outgoing_count
        for node in result.nodes
    ) == stats.total_edges


def test_deterministic_graph(analyzer):

    files = {
        "main.py": "import utils",
        "utils.py": "x = 1"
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


def test_json_serialization(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": "import os"
        })
    )

    assert "total_edges" in result.model_dump_json()