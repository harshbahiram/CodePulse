import ast

import pytest

from app.metrics.exception_handling import (
    ExceptionHandlingAnalyzer
)


def analyze(source):

    return ExceptionHandlingAnalyzer().analyze(
        ast.parse(source)
    )


def make_source(exception, body="pass"):

    return (
        "try:\n"
        "    work()\n"
        f"except{exception}:\n"
        f"    {body}\n"
    )


def test_bare_except():

    result = analyze(
        make_source("")
    )

    assert result.metrics.bare_handlers == 1

    assert result.handlers[0].is_bare


@pytest.mark.parametrize(
    "exception, expected",
    [
        (" Exception", {"Exception"}),

        (" BaseException", {"BaseException"}),

        (
            " builtins.Exception",
            {"Exception"}
        ),

        (
            " (ValueError, Exception)",
            {"Exception"}
        ),

        (
            " (Exception, BaseException)",
            {"Exception", "BaseException"}
        ),

        (
            " ExceptionGroup",
            {"ExceptionGroup"}
        ),

        (
            " BaseExceptionGroup",
            {"BaseExceptionGroup"}
        )
    ]
)
def test_broad_exception_types(
    exception,
    expected
):

    result = analyze(
        make_source(exception)
    )

    assert result.metrics.broad_handlers == 1

    assert set(
        result.handlers[0].broad_exception_types
    ) == expected


@pytest.mark.parametrize(
    "exception",
    [
        " ValueError",

        " TypeError",

        " CustomError",

        " (ValueError, TypeError)",

        " custom.Exception"
    ]
)
def test_specific_exception_types(exception):

    result = analyze(
        make_source(exception)
    )

    assert result.metrics.broad_handlers == 0

@pytest.mark.parametrize(
    "body",
    [
        "pass",

        "...",

        "'ignored'",

        "pass\n    pass",

        "'ignored'\n    pass"
    ]
)
def test_silent_handler(body):

    result = analyze(
        make_source(" ValueError", body)
    )

    assert result.metrics.silent_handlers == 1


@pytest.mark.parametrize(
    "body",
    [
        "raise",

        "raise RuntimeError()",

        "logger.exception('failed')",

        "recover()",

        "error = True",

        "print('failed')"
    ]
)
def test_non_silent_handler(body):

    result = analyze(
        make_source(" ValueError", body)
    )

    assert result.metrics.silent_handlers == 0


def test_direct_reraise():

    result = analyze(
        make_source(" Exception", "raise")
    )

    assert result.handlers[0].directly_reraises

    assert (
        result.metrics.directly_reraising_handlers
        == 1
    )


def test_explicit_raise_not_direct_reraise():

    result = analyze(
        make_source(
            " Exception",
            "raise RuntimeError()"
        )
    )

    assert not result.handlers[0].directly_reraises

def test_multiple_handlers():

    result = analyze("""
try:
    work()
except ValueError:
    recover()
except TypeError:
    pass
except Exception:
    log_error()
""")

    assert result.metrics.total_handlers == 3

    assert result.metrics.broad_handlers == 1

    assert result.metrics.silent_handlers == 1


def test_nested_handlers():

    result = analyze("""
try:
    try:
        work()
    except ValueError:
        pass
except Exception:
    recover()
""")

    assert result.metrics.total_handlers == 2

    assert result.metrics.broad_handlers == 1

    assert result.metrics.silent_handlers == 1


def test_async_function():

    result = analyze("""
async def process():
    try:
        await work()
    except Exception:
        pass
""")

    assert result.metrics.total_handlers == 1

    assert result.metrics.broad_handlers == 1

    assert result.metrics.silent_handlers == 1


def test_exception_group():

    result = analyze("""
try:
    work()
except* ValueError:
    pass
""")

    assert result.metrics.exception_group_handlers == 1

    assert result.handlers[0].is_exception_group


def test_broad_exception_group_handler():

    result = analyze("""
try:
    work()
except* Exception:
    recover()
""")

    assert result.metrics.broad_handlers == 1

    assert result.metrics.exception_group_handlers == 1


def test_finally_without_handler():

    result = analyze("""
try:
    work()
finally:
    cleanup()
""")

    assert result.metrics.total_handlers == 0


def test_handler_location():

    result = analyze(
        "try:\n"
        "    work()\n"
        "except ValueError:\n"
        "    pass"
    )

    handler = result.handlers[0]

    assert handler.start_line == 3

    assert handler.end_line == 4

    assert handler.start_column == 0


def test_empty_module():

    result = analyze("")

    assert result.handlers == ()

    assert result.metrics.total_handlers == 0


def test_invalid_node():

    with pytest.raises(TypeError):

        ExceptionHandlingAnalyzer().analyze(
            ast.Constant(value=1)
        )


def test_analyzer_state_reset():

    analyzer = ExceptionHandlingAnalyzer()

    analyzer.analyze(
        ast.parse(
            make_source(" Exception")
        )
    )

    result = analyzer.analyze(
        ast.parse("x = 1")
    )

    assert result.metrics.total_handlers == 0

