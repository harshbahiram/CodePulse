import ast

import pytest

from app.metrics.call_discovery import (
    FunctionCallDiscovery,
    CallResolution,
    ArgumentKind,
    get_call_argument,
    classify_argument
)


def discover(source):

    return FunctionCallDiscovery().discover(
        ast.parse(source)
    )


@pytest.mark.parametrize(
    "source, expected",
    [
        (
            "eval(value)",
            "builtins.eval"
        ),

        (
            "exec(value)",
            "builtins.exec"
        ),

        (
            "compile(value, 'file', 'exec')",
            "builtins.compile"
        ),

        (
            "__import__(name)",
            "builtins.__import__"
        ),

        (
            "import builtins\nbuiltins.eval(value)",
            "builtins.eval"
        ),

        (
            "import builtins as b\nb.eval(value)",
            "builtins.eval"
        ),

        (
            "from builtins import eval as run\nrun(value)",
            "builtins.eval"
        ),

        (
            "import importlib as lib\nlib.import_module(name)",
            "importlib.import_module"
        ),

        (
            "from importlib import import_module as load\nload(name)",
            "importlib.import_module"
        )
    ]
)
def test_resolved_function_names(
    source,
    expected
):

    calls = discover(source)

    assert calls[0].qualified_name == expected

    assert calls[0].resolution != (
        CallResolution.UNRESOLVED
    )


@pytest.mark.parametrize(
    "source",
    [
        "calculator.eval(value)",

        "def eval(value):\n    return value\neval(value)",

        "eval = custom_function\neval(value)",

        "def process(eval):\n    eval(value)",

        "from custom_module import *\neval(value)",

        "import builtins as b\nb = custom_object\nb.eval(value)"
    ]
)
def test_unresolved_or_shadowed_calls(source):

    calls = discover(source)

    assert calls[-1].resolution == (
        CallResolution.UNRESOLVED
    )


def test_conflicting_import_aliases():

    calls = discover(
        "import builtins as b\n"
        "import custom_module as b\n"
        "b.eval(value)"
    )

    assert calls[0].resolution == (
        CallResolution.UNRESOLVED
    )


def test_relative_import_not_builtin():

    calls = discover(
        "from .helpers import eval\n"
        "eval(value)"
    )

    assert calls[0].resolution == (
        CallResolution.UNRESOLVED
    )


@pytest.mark.parametrize(
    "source, expected",
    [
        ('eval("1 + 2")', ArgumentKind.LITERAL),

        ("eval(value)", ArgumentKind.DYNAMIC),

        ("eval(input())", ArgumentKind.DYNAMIC),

        ('eval(f"{value}")', ArgumentKind.DYNAMIC),

        ("eval()", ArgumentKind.MISSING),

        ("eval(*args)", ArgumentKind.MISSING)
    ]
)
def test_argument_classification(
    source,
    expected
):

    call = discover(source)[0]

    argument = get_call_argument(
        call.node
    )

    assert classify_argument(argument) == expected


def test_keyword_argument():

    call = discover(
        "compile(source=value, filename='file', mode='exec')"
    )[0]

    argument = get_call_argument(
        call.node,
        keyword="source"
    )

    assert classify_argument(argument) == (
        ArgumentKind.DYNAMIC
    )


def test_nested_calls():

    calls = discover(
        "eval(input())"
    )

    names = {
        call.qualified_name
        for call in calls
    }

    assert names == {
        "builtins.eval",
        "builtins.input"
    }


def test_empty_module():

    assert discover("") == []


def test_invalid_ast_type():

    with pytest.raises(TypeError):

        FunctionCallDiscovery().discover(
            ast.Constant(value=1)
        )


def test_deterministic_call_order():

    source = (
        "exec(code)\n"
        "eval(expression)\n"
    )

    first = discover(source)

    second = discover(source)

    assert [
        call.qualified_name
        for call in first
    ] == [
        call.qualified_name
        for call in second
    ]