import ast

import pytest

from app.metrics.assignment_tracking import (
    AssignmentTracker
)


def resolve_last_call(source):

    tracker = AssignmentTracker()

    calls = tracker.discover(
        ast.parse(source)
    )

    call = calls[-1]

    return tracker.resolve(
        call.node.args[0],
        call.bindings
    )


def test_direct_assignment():

    result = resolve_last_call(
        'query = "SELECT * FROM users"\n'
        'cursor.execute(query)'
    )

    assert isinstance(result, ast.Constant)

    assert result.value == "SELECT * FROM users"


def test_fstring_assignment():

    result = resolve_last_call(
        'query = f"SELECT * FROM users WHERE id = {value}"\n'
        'cursor.execute(query)'
    )

    assert isinstance(result, ast.JoinedStr)


def test_assignment_chain():

    result = resolve_last_call(
        'query = "SELECT * FROM users"\n'
        'statement = query\n'
        'cursor.execute(statement)'
    )

    assert isinstance(result, ast.Constant)


def test_reassignment():

    result = resolve_last_call(
        'query = f"SELECT {value}"\n'
        'query = "SELECT 1"\n'
        'cursor.execute(query)'
    )

    assert isinstance(result, ast.Constant)

    assert result.value == "SELECT 1"


def test_assignment_snapshot():

    result = resolve_last_call(
        'query = f"SELECT {value}"\n'
        'statement = query\n'
        'query = "SELECT 1"\n'
        'cursor.execute(statement)'
    )

    assert isinstance(result, ast.JoinedStr)


def test_annotated_assignment():

    result = resolve_last_call(
        'query: str = "SELECT 1"\n'
        'cursor.execute(query)'
    )

    assert isinstance(result, ast.Constant)


def test_function_scope():

    result = resolve_last_call(
        'def process(value):\n'
        '    query = f"SELECT {value}"\n'
        '    cursor.execute(query)'
    )

    assert isinstance(result, ast.JoinedStr)


def test_unresolved_variable():

    result = resolve_last_call(
        'cursor.execute(query)'
    )

    assert isinstance(result, ast.Name)


def test_complex_control_flow_invalidates_binding():

    result = resolve_last_call(
        'query = "SELECT 1"\n'
        'if condition:\n'
        '    query = other_query\n'
        'cursor.execute(query)'
    )

    assert isinstance(result, ast.Name)


def test_empty_module():

    tracker = AssignmentTracker()

    assert tracker.discover(ast.parse("")) == []


def test_invalid_ast():

    with pytest.raises(TypeError):

        AssignmentTracker().discover(
            ast.Constant(value=1)
        )