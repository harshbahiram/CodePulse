import ast

import pytest

from app.metrics.complexity import (
    ComplexityCalculator
)


def calculate(source):

    tree = ast.parse(source)

    return ComplexityCalculator().calculate(
        tree.body[0]
    )


@pytest.mark.parametrize(
    "body, cyclomatic, cognitive",
    [
        ("return 1", 1, 0),

        ("if x:\n    pass", 2, 1),

        (
            "if x:\n    pass\nelse:\n    pass",
            2,
            2
        ),

        (
            "if x:\n    pass\nelif y:\n    pass",
            3,
            2
        ),

        (
            "if x:\n    if y:\n        pass",
            3,
            3
        ),

        (
            "for x in items:\n    pass",
            2,
            1
        ),

        (
            "while x:\n    pass",
            2,
            1
        ),

        (
            "return a and b and c",
            3,
            1
        ),

        (
            "return a and (b or c)",
            3,
            2
        ),

        (
            "return 1 if x else 0",
            2,
            1
        ),

        (
            "assert x",
            2,
            0
        ),

        (
            "return [x for x in items if x]",
            3,
            2
        ),

        (
            "try:\n    pass\nexcept ValueError:\n    pass",
            2,
            1
        ),

        (
            "try:\n    pass\nfinally:\n    pass",
            1,
            0
        ),

        (
            "with resource:\n    pass",
            1,
            0
        )
    ]
)
def test_complexity_constructs(
    body,
    cyclomatic,
    cognitive
):

    source = "def process():\n" + "\n".join(
        "    " + line
        for line in body.splitlines()
    )

    metrics = calculate(source)

    assert (
        metrics.cyclomatic_complexity
        == cyclomatic
    )

    assert (
        metrics.cognitive_complexity
        == cognitive
    )


def test_nested_function_excluded():

    metrics = calculate("""
def outer():

    def inner():

        if x:
            if y:
                pass

    return inner()
""")

    assert metrics.cyclomatic_complexity == 1

    assert metrics.cognitive_complexity == 0


def test_nested_class_excluded():

    metrics = calculate("""
def outer():

    class Inner:

        def process(self):

            if x:
                pass

    return Inner()
""")

    assert metrics.cyclomatic_complexity == 1

    assert metrics.cognitive_complexity == 0


def test_async_loop():

    metrics = calculate("""
async def process():

    async for item in items:

        if item:
            pass
""")

    assert metrics.cyclomatic_complexity == 3

    assert metrics.cognitive_complexity == 3


def test_match_statement():

    metrics = calculate("""
def process(value):

    match value:

        case 1:
            return "one"

        case 2:
            return "two"

        case _:
            return "other"
""")

    assert metrics.cyclomatic_complexity == 3

    assert metrics.cognitive_complexity == 1


def test_match_guard():

    metrics = calculate("""
def process(value):

    match value:

        case x if x > 0:
            return x

        case _:
            return 0
""")

    assert metrics.cyclomatic_complexity == 3

    assert metrics.cognitive_complexity == 2


def test_flat_conditions():

    metrics = calculate("""
def process():

    if a:
        pass

    if b:
        pass

    if c:
        pass
""")

    assert metrics.cyclomatic_complexity == 4

    assert metrics.cognitive_complexity == 3


def test_deep_nesting():

    metrics = calculate("""
def process():

    if a:
        if b:
            if c:
                pass
""")

    assert metrics.cyclomatic_complexity == 4

    assert metrics.cognitive_complexity == 6


def test_multiple_exception_handlers():

    metrics = calculate("""
def process():

    try:
        pass

    except ValueError:
        pass

    except TypeError:
        pass
""")

    assert metrics.cyclomatic_complexity == 3

    assert metrics.cognitive_complexity == 2


def test_invalid_node():

    with pytest.raises(TypeError):

        ComplexityCalculator().calculate(
            ast.parse("x = 1")
        )


def test_calculator_state_reset():

    calculator = ComplexityCalculator()

    first = ast.parse("""
def process():
    if x:
        pass
""").body[0]

    second = ast.parse("""
def simple():
    return 1
""").body[0]

    calculator.calculate(first)

    metrics = calculator.calculate(second)

    assert metrics.cyclomatic_complexity == 1

    assert metrics.cognitive_complexity == 0