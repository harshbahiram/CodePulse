import pytest

from app.parsers.python_parser import (
    PythonASTParser
)

from app.metrics.repository_metrics import (
    RepositoryMetricsCalculator
)


def calculate(sources):

    parser = PythonASTParser()

    parsed_files = {
        path: parser.parse(path, source)

        for path, source in sources.items()
    }

    return RepositoryMetricsCalculator().calculate(
        parsed_files
    )


def test_empty_repository():

    result = calculate({})

    assert result.total_files == 0

    assert result.total_functions == 0

    assert result.total_lines == 0

    assert result.duplication_percentage == 0


def test_source_line_counts():

    result = calculate({
        "main.py": "x = 1\n\ny = 2"
    })

    assert result.total_files == 1

    assert result.total_lines == 3

    assert result.non_empty_lines == 2

    assert result.blank_lines == 1


def test_multiple_files():

    result = calculate({
        "a.py": "x = 1",

        "b.py": "y = 2"
    })

    assert result.total_files == 2

    assert result.total_lines == 2


def test_function_counts():

    result = calculate({
        "main.py": """
def first():
    pass

async def second():
    pass
"""
    })

    assert result.total_functions == 2

    assert result.async_functions == 1


def test_class_counts():

    result = calculate({
        "main.py": """
class First:
    pass

class Second:
    pass
"""
    })

    assert result.total_classes == 2


def test_complexity_metrics():

    result = calculate({
        "main.py": """
def first():
    return True

def second(value):
    if value:
        return True
    return False
"""
    })

    assert result.average_cyclomatic_complexity == 1.5

    assert result.max_cyclomatic_complexity == 2

    assert result.average_cognitive_complexity == 0.5

    assert result.max_cognitive_complexity == 1


def test_function_size():

    result = calculate({
        "main.py": (
            "def first():\n"
            "    return True\n"
            "\n"
            "def second():\n"
            "    x = 1\n"
            "    return x"
        )
    })

    assert result.average_function_lines == 2.5

    assert result.max_function_lines == 3


def test_parameter_metrics():

    result = calculate({
        "main.py": """
def first(a, b):
    pass

def second(a, b, c, d):
    pass
"""
    })

    assert result.average_function_parameters == 3

    assert result.max_function_parameters == 4


def test_method_receiver_excluded():

    result = calculate({
        "main.py": """
class Service:
    def process(self, value):
        return value
"""
    })

    assert result.average_function_parameters == 1


def test_nesting_metrics():

    result = calculate({
        "main.py": """
def first():
    if ready:
        if valid:
            return True

def second():
    return False
"""
    })

    assert result.average_nesting_depth == 1

    assert result.max_nesting_depth == 2


def test_return_counts():

    result = calculate({
        "main.py": """
def first(value):
    if value:
        return True
    return False

def second():
    return None
"""
    })

    assert result.total_return_statements == 3


def test_duplication_metrics():

    source = (
        "def process():\n"
        "    data = read_data()\n"
        "    validate(data)\n"
        "    clean(data)\n"
        "    transform(data)\n"
        "    save(data)\n"
        "    log(data)"
    )

    result = calculate({
        "a.py": source,

        "b.py": source.replace(
            "def process():",
            "def execute():"
        )
    })

    assert result.duplicate_groups >= 1

    assert result.duplicated_lines == 12

    assert result.duplication_percentage == 85.71


def test_no_functions():

    result = calculate({
        "main.py": "x = 1"
    })

    assert result.average_function_lines == 0

    assert result.max_cyclomatic_complexity == 0


def test_deterministic_metrics():

    sources = {
        "a.py": "x = 1",

        "b.py": "y = 2"
    }

    first = calculate(sources)

    second = calculate(
        dict(reversed(list(sources.items())))
    )

    assert first == second


def test_invalid_path_mapping():

    parsed = PythonASTParser().parse(
        "main.py",
        "x = 1"
    )

    with pytest.raises(ValueError):

        RepositoryMetricsCalculator().calculate({
            "different.py": parsed
        })