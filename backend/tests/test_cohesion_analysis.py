import ast

import pytest

from app.metrics.cohesion_analysis import (
    ModuleCohesionAnalyzer,
)


@pytest.fixture
def analyzer():
    return ModuleCohesionAnalyzer()


def test_empty_module(analyzer):
    result = analyzer.analyze(ast.parse("pass"))

    assert result.function_count == 0
    assert result.cohesion is None


def test_single_function(analyzer):
    result = analyzer.analyze(
        ast.parse("def first(): pass")
    )

    assert result.function_count == 1
    assert result.cohesion is None


def test_unrelated_functions(analyzer):
    source = """
def first():
    return 1

def second():
    return 2
"""

    result = analyzer.analyze(ast.parse(source))

    assert result.total_function_pairs == 1
    assert result.related_function_pairs == 0
    assert result.cohesion == 0.0


def test_shared_module_variable(analyzer):
    source = """
balance = 100

def first():
    return balance

def second():
    return balance
"""

    result = analyzer.analyze(ast.parse(source))

    assert result.cohesion == 1.0


def test_direct_function_call(analyzer):
    source = """
def helper():
    return 1

def first():
    return helper()
"""

    result = analyzer.analyze(ast.parse(source))

    assert result.cohesion == 1.0


def test_common_helper_function(analyzer):
    source = """
def helper():
    return 1

def first():
    return helper()

def second():
    return helper()
"""

    result = analyzer.analyze(ast.parse(source))

    assert result.total_function_pairs == 3
    assert result.related_function_pairs == 3
    assert result.cohesion == 1.0


def test_partially_related_functions(analyzer):
    source = """
value = 10

def first():
    return value

def second():
    return value

def third():
    return 100
"""

    result = analyzer.analyze(ast.parse(source))

    assert result.total_function_pairs == 3
    assert result.related_function_pairs == 1
    assert result.cohesion == 0.3333


def test_parameter_shadowing(analyzer):
    source = """
value = 10

def first(value):
    return value

def second():
    return value
"""

    result = analyzer.analyze(ast.parse(source))

    assert result.cohesion == 0.0


def test_local_variable_shadowing(analyzer):
    source = """
value = 10

def first():
    value = 20
    return value

def second():
    return value
"""

    result = analyzer.analyze(ast.parse(source))

    assert result.cohesion == 0.0


def test_global_variable_assignment(analyzer):
    source = """
balance = 100

def first():
    global balance
    balance += 10

def second():
    return balance
"""

    result = analyzer.analyze(ast.parse(source))

    assert result.cohesion == 1.0


def test_async_functions(analyzer):
    source = """
value = 10

async def first():
    return value

async def second():
    return value
"""

    result = analyzer.analyze(ast.parse(source))

    assert result.function_count == 2
    assert result.cohesion == 1.0


def test_nested_functions_excluded(analyzer):
    source = """
def first():
    def nested():
        return 1

    return nested()

def second():
    return 2
"""

    result = analyzer.analyze(ast.parse(source))

    assert result.function_count == 2


def test_class_methods_excluded(analyzer):
    source = """
class User:
    def first(self):
        return 1

    def second(self):
        return 2
"""

    result = analyzer.analyze(ast.parse(source))

    assert result.function_count == 0
    assert result.cohesion is None


def test_imported_functions_not_shared_state(analyzer):
    source = """
import math

def first():
    return math.sqrt(4)

def second():
    return math.sqrt(9)
"""

    result = analyzer.analyze(ast.parse(source))

    assert result.cohesion == 0.0


def test_annotated_module_variable(analyzer):
    source = """
value: int = 10

def first():
    return value

def second():
    return value
"""

    result = analyzer.analyze(ast.parse(source))

    assert result.cohesion == 1.0


def test_shadowed_helper_function(analyzer):
    source = """
def helper():
    return 1

def first(helper):
    return helper()
"""

    result = analyzer.analyze(ast.parse(source))

    assert result.cohesion == 0.0


def test_function_limit(analyzer, monkeypatch):
    monkeypatch.setattr(
        "app.metrics.cohesion_analysis."
        "MAX_COHESION_FUNCTIONS",
        2,
    )

    source = """
def first(): pass
def second(): pass
def third(): pass
"""

    result = analyzer.analyze(ast.parse(source))

    assert result.function_count == 3
    assert result.analyzed_functions == 2
    assert result.analysis_limit_reached is True


def test_invalid_ast(analyzer):
    with pytest.raises(TypeError):
        analyzer.analyze(None)


def test_deterministic_result(analyzer):
    tree = ast.parse(
        "def first(): pass\n"
        "def second(): pass\n"
    )

    first = analyzer.analyze(tree)
    second = analyzer.analyze(tree)

    assert first.model_dump() == second.model_dump()