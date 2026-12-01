import ast

from app.metrics.class_discovery import (
    ClassDiscovery
)


def discover(source):

    return ClassDiscovery().discover(
        ast.parse(source)
    )


def test_simple_class():

    classes = discover("class Service: pass")

    assert len(classes) == 1

    assert classes[0].name == "Service"


def test_nested_class():

    classes = discover("""
class Outer:
    class Inner:
        pass
""")

    assert [
        target.qualified_name
        for target in classes
    ] == [
        "Outer",
        "Outer.Inner"
    ]


def test_class_inside_function():

    classes = discover("""
def factory():
    class Service:
        pass
""")

    assert classes[0].qualified_name == (
        "factory.Service"
    )


def test_class_inside_async_function():

    classes = discover("""
async def factory():
    class Service:
        pass
""")

    assert classes[0].qualified_name == (
        "factory.Service"
    )


def test_class_inside_method():

    classes = discover("""
class Service:
    def create(self):
        class Result:
            pass
""")

    assert classes[1].qualified_name == (
        "Service.create.Result"
    )


def test_class_inside_condition():

    classes = discover("""
if enabled:
    class Service:
        pass
""")

    assert len(classes) == 1


def test_no_classes():

    assert discover("x = 10") == []


def test_source_order():

    classes = discover("""
class Zebra:
    pass

class Apple:
    pass
""")

    assert [
        target.name
        for target in classes
    ] == ["Zebra", "Apple"]


def test_discovery_state_reset():

    discovery = ClassDiscovery()

    discovery.discover(
        ast.parse("class First: pass")
    )

    classes = discovery.discover(
        ast.parse("class Second: pass")
    )

    assert len(classes) == 1

    assert classes[0].name == "Second"