import ast

import pytest

from app.metrics.size_metrics import (
    FunctionSizeCalculator,
    ClassSizeCalculator,
    DirectMethodDiscovery,
    discover_method_nodes
)


def function_metrics(
    source,
    is_method=False
):

    node = ast.parse(source).body[0]

    return FunctionSizeCalculator().calculate(
        node,
        is_method=is_method
    )


def class_metrics(source):

    node = ast.parse(source).body[0]

    return ClassSizeCalculator().calculate(
        node
    )

def test_single_line_function():

    metrics = function_metrics(
        "def process(): pass"
    )

    assert metrics.total_lines == 1


def test_multiline_function():

    metrics = function_metrics(
        "def process():\n"
        "    x = 1\n"
        "    return x"
    )

    assert metrics.total_lines == 3


def test_blank_lines_included():

    metrics = function_metrics(
        "def process():\n"
        "    x = 1\n\n"
        "    return x"
    )

    assert metrics.total_lines == 4


def test_decorators_excluded():

    metrics = function_metrics(
        "@decorator\n"
        "def process():\n"
        "    pass"
    )

    assert metrics.total_lines == 2


def test_async_function():

    metrics = function_metrics(
        "async def process():\n"
        "    pass"
    )

    assert metrics.total_lines == 2


@pytest.mark.parametrize(
    "signature, expected",
    [
        ("", 0),
        ("a", 1),
        ("a, b, c", 3),
        ("a, b, /, c", 3),
        ("a, *, b", 2),
        ("*args", 1),
        ("**kwargs", 1),
        ("a, *args, b, **kwargs", 4),
        ("a=1, b=2", 2)
    ]
)
def test_parameter_count(
    signature,
    expected
):

    metrics = function_metrics(
        f"def process({signature}): pass"
    )

    assert metrics.total_parameters == expected


def test_instance_receiver_excluded():

    metrics = function_metrics(
        "def process(self, a, b): pass",
        is_method=True
    )

    assert metrics.total_parameters == 2

    assert metrics.receiver_excluded


def test_class_receiver_excluded():

    metrics = function_metrics(
        "@classmethod\n"
        "def process(cls, a): pass",
        is_method=True
    )

    assert metrics.total_parameters == 1


def test_static_method_receiver_not_excluded():

    metrics = function_metrics(
        "@staticmethod\n"
        "def process(self, a): pass",
        is_method=True
    )

    assert metrics.total_parameters == 2

    assert not metrics.receiver_excluded


def test_normal_function_self_counted():

    metrics = function_metrics(
        "def process(self, a): pass"
    )

    assert metrics.total_parameters == 2


def test_positional_only_receiver():

    metrics = function_metrics(
        "def process(self, /, a): pass",
        is_method=True
    )

    assert metrics.total_parameters == 1

    assert metrics.positional_only_parameters == 0


def test_parameter_breakdown():

    metrics = function_metrics(
        "def process(a, /, b, *args, c, **kwargs): pass"
    )

    assert metrics.positional_only_parameters == 1

    assert metrics.positional_parameters == 1

    assert metrics.keyword_only_parameters == 1

    assert metrics.has_varargs

    assert metrics.has_kwargs

    assert metrics.total_parameters == 5


def test_invalid_function_node():

    with pytest.raises(TypeError):

        FunctionSizeCalculator().calculate(
            ast.parse("x = 1")
        )

def test_class_length():

    metrics = class_metrics(
        "class Service:\n"
        "    x = 1\n"
        "    y = 2"
    )

    assert metrics.total_lines == 3


def test_empty_class():

    metrics = class_metrics(
        "class Service: pass"
    )

    assert metrics.total_methods == 0


def test_class_method_count():

    metrics = class_metrics("""
class Service:
    def first(self):
        pass

    def second(self):
        pass
""")

    assert metrics.total_methods == 2


def test_async_method_count():

    metrics = class_metrics("""
class Service:
    async def first(self):
        pass

    def second(self):
        pass
""")

    assert metrics.total_methods == 2

    assert metrics.async_methods == 1


def test_nested_function_not_method():

    metrics = class_metrics("""
class Service:
    def process(self):
        def helper():
            pass
""")

    assert metrics.total_methods == 1


def test_nested_class_methods_excluded():

    metrics = class_metrics("""
class Outer:
    def process(self):
        pass

    class Inner:
        def helper(self):
            pass
""")

    assert metrics.total_methods == 1


def test_conditional_class_methods():

    metrics = class_metrics("""
class Service:
    if enabled:
        def process(self):
            pass
""")

    assert metrics.total_methods == 1


def test_static_and_class_methods():

    metrics = class_metrics("""
class Service:
    @staticmethod
    def first():
        pass

    @classmethod
    def second(cls):
        pass
""")

    assert metrics.total_methods == 2


def test_inherited_methods_not_counted():

    metrics = class_metrics("""
class Child(Parent):
    pass
""")

    assert metrics.total_methods == 0


def test_invalid_class_node():

    with pytest.raises(TypeError):

        ClassSizeCalculator().calculate(
            ast.parse("x = 1")
        )


def test_discover_method_nodes():

    tree = ast.parse("""
def standalone():
    pass

class Service:
    def process(self):
        def helper():
            pass

    class Inner:
        def validate(self):
            pass
""")

    methods = discover_method_nodes(tree)

    assert {
        method.name
        for method in methods
    } == {
        "process",
        "validate"
    }


def test_direct_method_discovery_reset():

    discovery = DirectMethodDiscovery()

    first = ast.parse("""
class First:
    def process(self):
        pass
""").body[0]

    second = ast.parse(
        "class Second: pass"
    ).body[0]

    discovery.discover(first)

    assert discovery.discover(second) == []

