from unittest.mock import Mock

import pytest

from app.analyzers.python_ast_analyzer import (
    PythonASTAnalyzer
)

from app.analyzers.python_symbol_analyzer import (
    PythonSymbolAnalyzer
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

    return PythonSymbolAnalyzer()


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
            "main.py": "def main():\n    pass"
        })
    )

    assert result.status == AnalysisStatus.SUCCESS

    assert result.statistics.total_functions == 1


def test_multiple_files(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": "import os",

            "utils.py": "def helper():\n    pass"
        })
    )

    assert result.statistics.analyzed_files == 2

    assert result.statistics.total_imports == 1

    assert result.statistics.total_functions == 1


def test_method_statistics(analyzer):

    result = analyzer.analyze(
        make_context({
            "service.py": (
                "class Service:\n"
                "    def save(self):\n"
                "        pass"
            )
        })
    )

    assert result.statistics.total_classes == 1

    assert result.statistics.total_methods == 1

    assert result.statistics.total_functions == 1


def test_async_statistics(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": (
                "async def fetch():\n"
                "    pass"
            )
        })
    )

    assert result.statistics.total_async_functions == 1


def test_nested_function_statistics(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": (
                "def outer():\n"
                "    def inner():\n"
                "        pass"
            )
        })
    )

    assert result.statistics.total_functions == 2

    assert result.statistics.total_nested_functions == 1


def test_parameter_statistics(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": (
                "def add(a, b):\n"
                "    return a + b"
            )
        })
    )

    assert result.statistics.total_parameters == 2


def test_documentation_statistics(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": (
                'class User:\n'
                '    """User model."""\n'
                '    def save(self):\n'
                '        """Save user."""\n'
                '        pass'
            )
        })
    )

    assert result.statistics.documented_classes == 1

    assert result.statistics.documented_functions == 1


def test_missing_source(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": None
        })
    )

    assert result.status == AnalysisStatus.PARTIAL

    assert result.statistics.skipped_files == 1


def test_invalid_python(analyzer):

    result = analyzer.analyze(
        make_context({
            "broken.py": "def broken(",

            "valid.py": "import os"
        })
    )

    assert result.status == AnalysisStatus.PARTIAL

    assert result.statistics.analyzed_files == 1

    assert result.statistics.skipped_files == 1


def test_reuse_parsed_trees(analyzer):

    context = make_context({
        "main.py": "def main():\n    pass"
    })

    ast_report, parsed_files = (
        PythonASTAnalyzer().analyze_with_trees(
            context
        )
    )

    result = analyzer.analyze_parsed(
        ast_report,
        parsed_files
    )

    assert result.statistics.total_functions == 1


def test_truncated_tree(analyzer):

    result = analyzer.analyze(
        make_context(
            {"main.py": "import os"},
            truncated=True
        )
    )

    assert result.tree_truncated

    assert result.status == AnalysisStatus.PARTIAL


def test_symbol_limit(analyzer, monkeypatch):

    monkeypatch.setattr(
        "app.parsers.symbol_extractor.MAX_SYMBOLS_PER_FILE",
        1
    )

    result = analyzer.analyze(
        make_context({
            "main.py": "import os\nimport sys"
        })
    )

    assert result.statistics.truncated_files == 1

    assert result.status == AnalysisStatus.PARTIAL


def test_empty_repository(analyzer):

    result = analyzer.analyze(
        make_context({})
    )

    assert result.statistics.total_python_files == 0

    assert result.statistics.total_functions == 0

    assert result.status == AnalysisStatus.SUCCESS


def test_non_python_files(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.js": "const x = 1;"
        })
    )

    assert result.statistics.total_python_files == 0


def test_statistics_consistency(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": (
                "import os\n"
                "def main():\n"
                "    pass"
            ),

            "missing.py": None
        })
    )

    stats = result.statistics

    assert (
        stats.analyzed_files
        + stats.skipped_files
        == stats.total_python_files
    )

    assert stats.total_functions == sum(
        len(file.functions)
        for file in result.files
    )

    assert stats.total_imports == sum(
        len(file.imports)
        for file in result.files
    )


def test_deterministic_results(analyzer):

    files = {
        "main.py": "import os",

        "utils.py": "def helper():\n    pass"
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

    assert "total_imports" in result.model_dump_json()