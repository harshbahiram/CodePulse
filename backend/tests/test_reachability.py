import ast

import pytest

from app.metrics.reachability import (
    ReachabilityAnalyzer
)


def analyze(source):

    return ReachabilityAnalyzer().analyze(
        ast.parse(source)
    )


def test_code_after_return():

    result = analyze("""
def process():
    return True
    print("unreachable")
""")

    assert result.total_unreachable_statements == 1


def test_code_after_raise():

    result = analyze("""
def process():
    raise ValueError()
    print("unreachable")
""")

    assert result.total_unreachable_statements == 1


def test_code_after_break():

    result = analyze("""
for item in items:
    break
    print(item)
""")

    assert result.total_unreachable_statements == 1


def test_code_after_continue():

    result = analyze("""
for item in items:
    continue
    print(item)
""")

    assert result.total_unreachable_statements == 1


def test_multiple_unreachable_statements():

    result = analyze("""
def process():
    return True
    x = 1
    y = 2
    print(x, y)
""")

    assert len(result.unreachable_blocks) == 1

    assert result.total_unreachable_statements == 3


def test_both_if_branches_terminate():

    result = analyze("""
def process(x):
    if x:
        return 1
    else:
        return 0
    print("unreachable")
""")

    assert result.total_unreachable_statements == 1


def test_single_if_branch_terminates():

    result = analyze("""
def process(x):
    if x:
        return 1
    print("reachable")
""")

    assert result.total_unreachable_statements == 0


def test_loop_exit_does_not_terminate_function():

    result = analyze("""
def process():
    for item in items:
        break
    print("reachable")
""")

    assert result.total_unreachable_statements == 0


def test_nested_function_independent():

    result = analyze("""
def outer():
    def inner():
        return 1
    print("reachable")
""")

    assert result.total_unreachable_statements == 0


def test_nested_unreachable_code():

    result = analyze("""
def outer():
    def inner():
        return 1
        print("unreachable")
    return inner
""")

    assert result.total_unreachable_statements == 1


def test_async_function():

    result = analyze("""
async def process():
    return True
    await save()
""")

    assert result.total_unreachable_statements == 1


def test_exception_handler():

    result = analyze("""
def process():
    try:
        work()
    except ValueError:
        raise
        print("unreachable")
""")

    assert result.total_unreachable_statements == 1


def test_finally_remains_reachable():

    result = analyze("""
def process():
    try:
        return True
    finally:
        cleanup()
""")

    assert result.total_unreachable_statements == 0


def test_unreachable_location():

    result = analyze(
        "def process():\n"
        "    return True\n"
        "    x = 1\n"
        "    y = 2"
    )

    block = result.unreachable_blocks[0]

    assert block.start_line == 3

    assert block.end_line == 4

    assert block.termination_line == 2

    assert block.termination_type == "return"


def test_no_unreachable_code():

    result = analyze("""
def process():
    x = 1
    return x
""")

    assert result.unreachable_blocks == ()


def test_empty_module():

    result = analyze("")

    assert result.total_unreachable_statements == 0


def test_invalid_node():

    with pytest.raises(TypeError):

        ReachabilityAnalyzer().analyze(
            ast.Constant(value=1)
        )


def test_analyzer_state_reset():

    analyzer = ReachabilityAnalyzer()

    analyzer.analyze(
        ast.parse(
            "def f():\n"
            "    return 1\n"
            "    print(1)"
        )
    )

    result = analyzer.analyze(
        ast.parse("x = 1")
    )

    assert result.unreachable_blocks == ()