import ast

import pytest

from app.metrics.import_usage import (
    ImportUsageAnalyzer
)


def analyze(source, path="app/main.py"):

    return ImportUsageAnalyzer().analyze(
        ast.parse(source),
        file_path=path
    )


def unused(source, path="app/main.py"):

    return {
        binding.binding_name
        for binding in analyze(
            source,
            path
        ).unused_imports
    }


@pytest.mark.parametrize(
    "source, expected",
    [
        (
            "import os",
            {"os"}
        ),
        (
            "import os\nos.getcwd()",
            set()
        ),
        (
            "import pandas as pd",
            {"pd"}
        ),
        (
            "import pandas as pd\npd.DataFrame()",
            set()
        ),
        (
            "from pathlib import Path",
            {"Path"}
        ),
        (
            "from pathlib import Path\nPath('.')",
            set()
        ),
        (
            "import os, json\njson.loads('{}')",
            {"os"}
        ),
        (
            "import os.path\nos.path.exists('.')",
            set()
        ),
        (
            "from .service import Service",
            {"Service"}
        ),
        (
            "from __future__ import annotations",
            set()
        ),
        (
            "from service import Service as Service",
            set()
        ),
        (
            "import os\n__all__ = ['os']",
            set()
        ),
        (
            "import os\nexec('os.getcwd()')",
            set()
        ),
        (
            "import os\nfrom module import *",
            set()
        ),
        (
            "import os\nx = lambda: os.getcwd()",
            set()
        ),
        (
            "import os\nx = [i for i in items]",
            set()
        )
    ]
)
def test_import_usage(source, expected):

    assert unused(source) == expected


def test_import_used_in_function():

    assert unused("""
import json

def process():
    return json.loads("{}")
""") == set()


def test_shadowed_import():

    assert unused("""
import json

def process(json):
    return json
""") == {"json"}


def test_local_import():

    assert unused("""
def process():
    import os
    return True
""") == {"os"}


def test_local_import_used():

    assert unused("""
def process():
    import os
    return os.getcwd()
""") == set()


def test_nested_function_usage():

    assert unused("""
def outer():
    import os

    def inner():
        return os.getcwd()

    return inner
""") == set()


def test_annotation_usage():

    assert unused("""
from pathlib import Path

def process(path: Path):
    pass
""") == set()


def test_string_annotation_usage():

    assert unused("""
from pathlib import Path

def process(path: "Path"):
    pass
""") == set()


def test_package_initializer():

    assert unused(
        "from .service import Service",
        "app/__init__.py"
    ) == set()


def test_stub_file():

    assert unused(
        "from pathlib import Path",
        "app/service.pyi"
    ) == set()


def test_import_statistics():

    result = analyze("""
import os
import json
from __future__ import annotations

json.loads("{}")
""")

    assert result.total_imports == 3

    assert result.used_imports == 1

    assert result.exempt_imports == 1

    assert len(result.unused_imports) == 1


def test_import_location():

    result = analyze("import os")

    binding = result.unused_imports[0]

    assert binding.line_number == 1

    assert binding.column == 7


def test_analyzer_state_reset():

    analyzer = ImportUsageAnalyzer()

    analyzer.analyze(
        ast.parse("import os")
    )

    result = analyzer.analyze(
        ast.parse("x = 1")
    )

    assert result.total_imports == 0