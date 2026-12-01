import ast

from app.metrics.function_discovery import (
    FunctionDiscovery
)


def discover(source):

    return FunctionDiscovery().discover(
        ast.parse(source)
    )


def test_regular_function():

    functions = discover(
        "def process(): pass"
    )

    assert len(functions) == 1

    assert functions[0].name == "process"

    assert not functions[0].is_async


def test_async_function():

    functions = discover(
        "async def process(): pass"
    )

    assert functions[0].is_async


def test_class_method():

    functions = discover("""
class Service:
    def process(self):
        pass
""")

    assert functions[0].qualified_name == (
        "Service.process"
    )


def test_nested_function():

    functions = discover("""
def outer():
    def inner():
        pass
""")

    assert [
        function.qualified_name
        for function in functions
    ] == [
        "outer",
        "outer.inner"
    ]


def test_nested_class():

    functions = discover("""
class Outer:
    class Inner:
        def process(self):
            pass
""")

    assert functions[0].qualified_name == (
        "Outer.Inner.process"
    )


def test_function_inside_condition():

    functions = discover("""
if True:
    def process():
        pass
""")

    assert len(functions) == 1


def test_no_functions():

    assert discover("x = 10") == []


def test_source_order():

    functions = discover("""
def zebra():
    pass

def apple():
    pass
""")

    assert [
        function.name
        for function in functions
    ] == ["zebra", "apple"]


def test_discovery_state_reset():

    discovery = FunctionDiscovery()

    discovery.discover(
        ast.parse("def first(): pass")
    )

    functions = discovery.discover(
        ast.parse("def second(): pass")
    )

    assert len(functions) == 1

    assert functions[0].name == "second"