import ast

import pytest

from app.parsers.python_parser import (
    PythonASTParser
)

from app.parsers.exceptions import (
    PythonSyntaxError,
    PythonSourceLimitError,
    PythonASTLimitError,
    InvalidPythonSourceError
)


@pytest.fixture
def parser():

    return PythonASTParser()


def test_valid_python(parser):

    result = parser.parse(
        "main.py",
        "x = 10"
    )

    assert isinstance(
        result.tree,
        ast.Module
    )

    assert result.path == "main.py"


def test_empty_source(parser):

    result = parser.parse(
        "empty.py",
        ""
    )

    assert result.metrics.total_lines == 0

    assert result.metrics.total_nodes == 1

    assert result.metrics.max_depth == 1


def test_assignment_node(parser):

    result = parser.parse(
        "main.py",
        "x = 10"
    )

    assert result.metrics.node_counts["Assign"] == 1

    assert result.metrics.node_counts["Constant"] == 1


def test_function_node(parser):

    result = parser.parse(
        "main.py",
        "def greet():\n    return 'Hello'"
    )

    assert result.metrics.node_counts[
        "FunctionDef"
    ] == 1

    assert result.metrics.node_counts[
        "Return"
    ] == 1


def test_async_function_node(parser):

    result = parser.parse(
        "main.py",
        "async def greet():\n    pass"
    )

    assert result.metrics.node_counts[
        "AsyncFunctionDef"
    ] == 1


def test_class_node(parser):

    result = parser.parse(
        "main.py",
        "class User:\n    pass"
    )

    assert result.metrics.node_counts[
        "ClassDef"
    ] == 1


def test_import_nodes(parser):

    result = parser.parse(
        "main.py",
        "import os\nfrom pathlib import Path"
    )

    assert result.metrics.node_counts[
        "Import"
    ] == 1

    assert result.metrics.node_counts[
        "ImportFrom"
    ] == 1


def test_line_statistics(parser):

    source = "x = 1\n\n# Comment\ny = 2\n"

    result = parser.parse(
        "main.py",
        source
    )

    assert result.metrics.total_lines == 4

    assert result.metrics.blank_lines == 1

    assert result.metrics.non_empty_lines == 3


def test_unicode_source_bytes(parser):

    source = "name = 'नमस्कार'"

    result = parser.parse(
        "main.py",
        source
    )

    assert result.metrics.source_bytes == len(
        source.encode("utf-8")
    )


def test_node_count_consistency(parser):

    result = parser.parse(
        "main.py",
        "x = 10\ny = x + 5"
    )

    assert sum(
        result.metrics.node_counts.values()
    ) == result.metrics.total_nodes


def test_ast_depth(parser):

    result = parser.parse(
        "main.py",
        "x = 10"
    )

    assert result.metrics.max_depth == 4


@pytest.mark.parametrize(
    "source",
    [
        "def broken(",
        "if True\n    pass",
        "def test():\npass"
    ]
)
def test_invalid_syntax(parser, source):

    with pytest.raises(PythonSyntaxError):

        parser.parse(
            "broken.py",
            source
        )


def test_syntax_error_location(parser):

    with pytest.raises(
        PythonSyntaxError
    ) as exc_info:

        parser.parse(
            "broken.py",
            "x = 1\nif True\n    pass"
        )

    assert exc_info.value.line_number == 2


def test_invalid_source_type(parser):

    with pytest.raises(
        InvalidPythonSourceError
    ):

        parser.parse(
            "main.py",
            None
        )


def test_null_bytes(parser):

    with pytest.raises(
        InvalidPythonSourceError
    ):

        parser.parse(
            "main.py",
            "x = 1\x00"
        )


def test_source_size_limit(
    parser,
    monkeypatch
):

    monkeypatch.setattr(
        "app.parsers.python_parser.MAX_SOURCE_BYTES",
        5
    )

    with pytest.raises(
        PythonSourceLimitError
    ):

        parser.parse(
            "main.py",
            "x = 123456"
        )


def test_unicode_byte_limit(
    parser,
    monkeypatch
):

    monkeypatch.setattr(
        "app.parsers.python_parser.MAX_SOURCE_BYTES",
        10
    )

    with pytest.raises(
        PythonSourceLimitError
    ):

        parser.parse(
            "main.py",
            "'नमस्कार'"
        )


def test_ast_node_limit(
    parser,
    monkeypatch
):

    monkeypatch.setattr(
        "app.parsers.python_parser.MAX_AST_NODES",
        2
    )

    with pytest.raises(
        PythonASTLimitError
    ):

        parser.parse(
            "main.py",
            "x = 1"
        )


def test_ast_depth_limit(
    parser,
    monkeypatch
):

    monkeypatch.setattr(
        "app.parsers.python_parser.MAX_AST_DEPTH",
        2
    )

    with pytest.raises(
        PythonASTLimitError
    ):

        parser.parse(
            "main.py",
            "x = 1"
        )


def test_source_is_not_executed(
    parser,
    tmp_path
):

    target = tmp_path / "created.txt"

    source = (
        f"open({str(target)!r}, 'w').write('test')"
    )

    parser.parse(
        "main.py",
        source
    )

    assert not target.exists()


def test_error_does_not_expose_source(parser):

    with pytest.raises(
        PythonSyntaxError
    ) as exc_info:

        parser.parse(
            "main.py",
            "secret_token = 'example-secret"
        )

    assert "example-secret" not in str(
        exc_info.value
    )


def test_deterministic_metrics(parser):

    source = "def greet():\n    return 'Hello'"

    first = parser.parse(
        "main.py",
        source
    )

    second = parser.parse(
        "main.py",
        source
    )

    assert (
        first.metrics.model_dump()
        == second.metrics.model_dump()
    )