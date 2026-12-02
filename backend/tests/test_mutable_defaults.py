import ast

import pytest

from app.metrics.mutable_defaults import (
    MutableDefaultAnalyzer
)


def analyze(source):

    node = ast.parse(source).body[0]

    return MutableDefaultAnalyzer().analyze(
        node
    )


@pytest.mark.parametrize(
    "expression, expected_type",
    [
        ("[]", "list"),
        ("{}", "dict"),
        ("{1, 2}", "set"),
        ("list()", "list"),
        ("dict()", "dict"),
        ("set()", "set"),
        ("bytearray()", "bytearray"),
        ("[x for x in items]", "list comprehension"),
        ("{x: x for x in items}", "dict comprehension"),
        ("{x for x in items}", "set comprehension")
    ]
)
def test_mutable_defaults(
    expression,
    expected_type
):

    results = analyze(
        f"def process(value={expression}): pass"
    )

    assert len(results) == 1

    assert results[0].default_type == expected_type

    assert results[0].parameter_name == "value"


@pytest.mark.parametrize(
    "expression",
    [
        "None",
        "True",
        "10",
        "3.14",
        "'hello'",
        "(1, 2)",
        "frozenset()",
        "DEFAULT_VALUE",
        "custom_factory()"
    ]
)
def test_unreported_defaults(expression):

    assert analyze(
        f"def process(value={expression}): pass"
    ) == []


def test_multiple_defaults():

    results = analyze(
        "def process(a, b=[], c={}): pass"
    )

    assert [
        result.parameter_name
        for result in results
    ] == ["b", "c"]


def test_positional_only_default():

    results = analyze(
        "def process(items=[], /): pass"
    )

    assert results[0].parameter_name == "items"


def test_keyword_only_default():

    results = analyze(
        "def process(*, items=[]): pass"
    )

    assert results[0].parameter_name == "items"


def test_required_keyword_only_parameter():

    results = analyze(
        "def process(*, required, items=[]): pass"
    )

    assert len(results) == 1

    assert results[0].parameter_name == "items"


def test_async_function():

    results = analyze(
        "async def process(items=[]): pass"
    )

    assert len(results) == 1


def test_constructor_classification():

    results = analyze(
        "def process(items=list()): pass"
    )

    assert results[0].is_constructor


def test_literal_classification():

    results = analyze(
        "def process(items=[]): pass"
    )

    assert not results[0].is_constructor


def test_default_location():

    results = analyze(
        "def process(items=[]): pass"
    )

    assert results[0].start_line == 1

    assert results[0].start_column == 18

    assert results[0].end_column == 20


def test_no_defaults():

    assert analyze(
        "def process(a, b): pass"
    ) == []


def test_invalid_node():

    with pytest.raises(TypeError):

        MutableDefaultAnalyzer().analyze(
            ast.parse("x = 1")
        )