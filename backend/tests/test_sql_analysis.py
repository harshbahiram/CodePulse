import ast

import pytest

from app.metrics.sql_analysis import (
    SQLExpressionAnalyzer,
    SQLExecutionAnalyzer,
    SQLConstructionType
)


@pytest.mark.parametrize(
    "source, expected",
    [
        (
            '"SELECT 1"',
            SQLConstructionType.STATIC
        ),
        (
            'f"SELECT {value}"',
            SQLConstructionType.F_STRING
        ),
        (
            '"SELECT " + value',
            SQLConstructionType.CONCATENATION
        ),
        (
            '"SELECT {}".format(value)',
            SQLConstructionType.FORMAT
        ),
        (
            '"SELECT %s" % value',
            SQLConstructionType.PERCENT_FORMAT
        ),
        (
            "query",
            SQLConstructionType.DYNAMIC
        )
    ]
)
def test_expression_classification(source, expected):

    expression = ast.parse(
        source,
        mode="eval"
    ).body

    assert (
        SQLExpressionAnalyzer.classify(expression)
        == expected
    )


@pytest.mark.parametrize(
    "source",
    [
        '"SELECT * FROM users"',
        '"select id from users"',
        '"UPDATE users SET active = 1"',
        'f"DELETE FROM users WHERE id = {value}"'
    ]
)
def test_sql_recognition(source):

    expression = ast.parse(
        source,
        mode="eval"
    ).body

    assert SQLExpressionAnalyzer.contains_sql(
        expression
    )


def test_non_sql_expression():

    expression = ast.parse(
        '"Hello world"',
        mode="eval"
    ).body

    assert not SQLExpressionAnalyzer.contains_sql(
        expression
    )


def test_direct_execution():

    executions = SQLExecutionAnalyzer().analyze(
        ast.parse(
            'cursor.execute(f"SELECT {value}")'
        )
    )

    assert len(executions) == 1

    assert executions[0].contains_sql


def test_assigned_query():

    executions = SQLExecutionAnalyzer().analyze(
        ast.parse(
            'query = f"SELECT {value}"\n'
            'cursor.execute(query)'
        )
    )

    assert executions[0].construction_type == (
        SQLConstructionType.F_STRING
    )


def test_parameterized_query():

    executions = SQLExecutionAnalyzer().analyze(
        ast.parse(
            'cursor.execute("SELECT ?", (value,))'
        )
    )

    assert executions[0].has_parameters

    assert executions[0].construction_type == (
        SQLConstructionType.STATIC
    )


def test_sqlalchemy_text():

    executions = SQLExecutionAnalyzer().analyze(
        ast.parse(
            'from sqlalchemy import text\n'
            'session.execute(text(f"SELECT {value}"))'
        )
    )

    assert executions[0].construction_type == (
        SQLConstructionType.F_STRING
    )


def test_unrelated_execution():

    executions = SQLExecutionAnalyzer().analyze(
        ast.parse(
            'worker.execute(task)'
        )
    )

    assert executions == []


def test_non_execution_call():

    executions = SQLExecutionAnalyzer().analyze(
        ast.parse(
            'print("SELECT * FROM users")'
        )
    )

    assert executions == []