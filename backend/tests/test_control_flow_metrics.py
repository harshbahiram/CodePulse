import ast

import pytest

from textwrap import dedent

from app.metrics.control_flow import (
    ControlFlowCalculator
)


def calculate(source):

    node = ast.parse(
        dedent(source)
    ).body[0]

    return ControlFlowCalculator().calculate(
        node
    )


def test_simple_function():

    result = calculate("""
        def process():
            return True
    """)

    assert result.max_nesting_depth == 0

    assert result.total_return_statements == 1


@pytest.mark.parametrize(
    "depth",
    [1, 2, 3, 4, 5, 8]
)
def test_nested_conditions(depth):

    lines = ["def process():"]

    for index in range(depth):

        lines.append(
            "    " * (index + 1)
            + f"if condition_{index}:"
        )

    lines.append(
        "    " * (depth + 1)
        + "return True"
    )

    result = calculate(
        "\n".join(lines)
    )

    assert result.max_nesting_depth == depth


def test_elif_does_not_increase_depth():

    result = calculate("""
        def process(x):
            if x == 1:
                return 1
            elif x == 2:
                return 2
            elif x == 3:
                return 3
            else:
                return 0
    """)

    assert result.max_nesting_depth == 1

    assert result.total_return_statements == 4


def test_nested_else():

    result = calculate("""
        def process(x):
            if x:
                pass
            else:
                if ready:
                    pass
    """)

    assert result.max_nesting_depth == 2


def test_nested_loop():

    result = calculate("""
        def process():
            for item in items:
                while ready:
                    if item.valid:
                        pass
    """)

    assert result.max_nesting_depth == 3


def test_try_except_finally():

    result = calculate("""
        def process():
            try:
                work()
            except ValueError:
                handle()
            finally:
                cleanup()
    """)

    assert result.max_nesting_depth == 1


def test_nested_try():

    result = calculate("""
        def process():
            if ready:
                try:
                    work()
                except ValueError:
                    pass
    """)

    assert result.max_nesting_depth == 2


def test_with_statement():

    result = calculate("""
        def process():
            with open("data.txt") as file:
                if file:
                    pass
    """)

    assert result.max_nesting_depth == 2


def test_async_control_flow():

    result = calculate("""
        async def process():
            async with manager:
                async for item in items:
                    if item:
                        return item
    """)

    assert result.max_nesting_depth == 3

    assert result.total_return_statements == 1


def test_match_statement():

    result = calculate("""
        def process(value):
            match value:
                case 1:
                    return True
                case _:
                    return False
    """)

    assert result.max_nesting_depth == 1

    assert result.total_return_statements == 2


def test_nested_function_excluded():

    result = calculate("""
        def outer():
            def inner():
                if ready:
                    return True
            return inner
    """)

    assert result.max_nesting_depth == 0

    assert result.total_return_statements == 1


def test_nested_class_excluded():

    result = calculate("""
        def outer():
            class Service:
                def process(self):
                    return True
            return Service
    """)

    assert result.total_return_statements == 1


def test_independent_branches():

    result = calculate("""
        def process():
            if first:
                pass
            if second:
                pass
            if third:
                pass
    """)

    assert result.max_nesting_depth == 1


def test_deepest_line():

    result = calculate(
        "def process():\n"
        "    if first:\n"
        "        if second:\n"
        "            pass"
    )

    assert result.deepest_line == 3


def test_no_returns():

    result = calculate("""
        def process():
            pass
    """)

    assert result.total_return_statements == 0


def test_bare_return():

    result = calculate("""
        def process():
            return
    """)

    assert result.total_return_statements == 1


def test_invalid_node():

    with pytest.raises(TypeError):

        ControlFlowCalculator().calculate(
            ast.parse("x = 1")
        )