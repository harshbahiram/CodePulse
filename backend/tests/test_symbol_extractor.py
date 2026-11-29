import pytest

from app.parsers.python_parser import PythonASTParser

from app.parsers.symbol_extractor import (
    PythonSymbolExtractor
)

from app.schemas.python_symbols import (
    FunctionKind,
    ParameterKind
)


@pytest.fixture
def extractor():

    return PythonSymbolExtractor()


def extract(extractor, source):

    parsed = PythonASTParser().parse(
        "example.py",
        source
    )

    return extractor.extract(parsed)


def test_normal_function(extractor):

    result = extract(
        extractor,
        "def greet():\n    pass"
    )

    assert len(result.functions) == 1

    assert result.functions[0].name == "greet"

    assert result.functions[0].kind == (
        FunctionKind.FUNCTION
    )


def test_async_function(extractor):

    result = extract(
        extractor,
        "async def fetch():\n    pass"
    )

    assert result.functions[0].is_async is True


def test_class_extraction(extractor):

    result = extract(
        extractor,
        "class User:\n    pass"
    )

    assert len(result.classes) == 1

    assert result.classes[0].name == "User"


def test_class_method(extractor):

    result = extract(
        extractor,
        "class User:\n"
        "    def save(self):\n"
        "        pass"
    )

    function = result.functions[0]

    assert function.kind == FunctionKind.METHOD

    assert function.qualified_name == "User.save"

    assert function.parent_scope == "User"


def test_nested_function(extractor):

    result = extract(
        extractor,
        "def outer():\n"
        "    def inner():\n"
        "        pass"
    )

    inner = result.functions[1]

    assert inner.kind == (
        FunctionKind.NESTED_FUNCTION
    )

    assert inner.qualified_name == "outer.inner"


def test_nested_class(extractor):

    result = extract(
        extractor,
        "class Outer:\n"
        "    class Inner:\n"
        "        pass"
    )

    assert result.classes[1].qualified_name == (
        "Outer.Inner"
    )


def test_inheritance(extractor):

    result = extract(
        extractor,
        "class User(BaseModel, Serializable):\n"
        "    pass"
    )

    assert result.classes[0].bases == [
        "BaseModel",
        "Serializable"
    ]


def test_function_annotations(extractor):

    result = extract(
        extractor,
        "def greet(name: str) -> str:\n"
        "    return name"
    )

    function = result.functions[0]

    assert function.parameters[0].annotation == "str"

    assert function.return_annotation == "str"


def test_generic_annotations(extractor):

    result = extract(
        extractor,
        "def get() -> dict[str, int]:\n"
        "    return {}"
    )

    assert result.functions[0].return_annotation == (
        "dict[str, int]"
    )


def test_union_annotation(extractor):

    result = extract(
        extractor,
        "def get() -> str | None:\n"
        "    return None"
    )

    assert result.functions[0].return_annotation == (
        "str | None"
    )


def test_all_parameter_kinds(extractor):

    result = extract(
        extractor,
        "def example(a, /, b=10, *args, "
        "c, d=20, **kwargs):\n"
        "    pass"
    )

    parameters = result.functions[0].parameters

    assert [p.kind for p in parameters] == [
        ParameterKind.POSITIONAL_ONLY,
        ParameterKind.POSITIONAL_OR_KEYWORD,
        ParameterKind.VAR_POSITIONAL,
        ParameterKind.KEYWORD_ONLY,
        ParameterKind.KEYWORD_ONLY,
        ParameterKind.VAR_KEYWORD
    ]

    assert [p.has_default for p in parameters] == [
        False, True, False,
        False, True, False
    ]


def test_none_default(extractor):

    result = extract(
        extractor,
        "def example(*, value=None):\n"
        "    pass"
    )

    assert (
        result.functions[0]
        .parameters[0].has_default
        is True
    )


def test_decorators(extractor):

    result = extract(
        extractor,
        "@router.get('/users')\n"
        "async def users():\n"
        "    pass"
    )

    assert result.functions[0].decorators == [
        "router.get(...)"
    ]


def test_class_decorator(extractor):

    result = extract(
        extractor,
        "@dataclass\n"
        "class User:\n"
        "    pass"
    )

    assert result.classes[0].decorators == [
        "dataclass"
    ]


def test_function_docstring(extractor):

    result = extract(
        extractor,
        'def greet():\n'
        '    """Greet user."""\n'
        '    pass'
    )

    assert result.functions[0].has_docstring


def test_class_docstring(extractor):

    result = extract(
        extractor,
        'class User:\n'
        '    """User model."""\n'
        '    pass'
    )

    assert result.classes[0].has_docstring


def test_module_docstring(extractor):

    result = extract(
        extractor,
        '"""Example module."""\nx = 1'
    )

    assert result.has_module_docstring


def test_absolute_import(extractor):

    result = extract(
        extractor,
        "import os"
    )

    symbol = result.imports[0]

    assert symbol.module == "os"

    assert symbol.relative_level == 0

    assert symbol.is_from_import is False


def test_import_alias(extractor):

    result = extract(
        extractor,
        "import numpy as np"
    )

    assert result.imports[0].module == "numpy"

    assert result.imports[0].alias == "np"


def test_multiple_imports(extractor):

    result = extract(
        extractor,
        "import os, sys"
    )

    assert len(result.imports) == 2


def test_from_import(extractor):

    result = extract(
        extractor,
        "from fastapi import FastAPI as API"
    )

    symbol = result.imports[0]

    assert symbol.module == "fastapi"

    assert symbol.imported_name == "FastAPI"

    assert symbol.alias == "API"


@pytest.mark.parametrize(
    "source,module,level",
    [
        ("from . import utils", None, 1),

        ("from .utils import helper", "utils", 1),

        ("from ..core import config", "core", 2)
    ]
)
def test_relative_import(
    extractor,
    source,
    module,
    level
):

    result = extract(extractor, source)

    assert result.imports[0].module == module

    assert result.imports[0].relative_level == level


def test_star_import(extractor):

    result = extract(
        extractor,
        "from package import *"
    )

    assert result.imports[0].is_star_import


def test_import_inside_function(extractor):

    result = extract(
        extractor,
        "def load():\n"
        "    import os"
    )

    assert result.imports[0].parent_scope == "load"


def test_conditional_import(extractor):

    result = extract(
        extractor,
        "if True:\n"
        "    import os"
    )

    assert len(result.imports) == 1


def test_source_location(extractor):

    result = extract(
        extractor,
        "\ndef greet():\n"
        "    x = 1\n"
        "    return x"
    )

    function = result.functions[0]

    assert function.line_number == 2

    assert function.end_line_number == 4

    assert function.total_lines == 3


def test_no_literal_exposure(extractor):

    result = extract(
        extractor,
        '@decorator("private-token")\n'
        'def connect(password="secret-password"):\n'
        '    """Sensitive documentation."""\n'
        '    pass'
    )

    serialized = result.model_dump_json()

    assert "private-token" not in serialized

    assert "secret-password" not in serialized

    assert "Sensitive documentation" not in serialized


def test_empty_source(extractor):

    result = extract(extractor, "")

    assert result.functions == []

    assert result.classes == []

    assert result.imports == []


def test_extractor_state_reset(extractor):

    extract(
        extractor,
        "def first():\n    pass"
    )

    result = extract(
        extractor,
        "def second():\n    pass"
    )

    assert len(result.functions) == 1

    assert result.functions[0].name == "second"


def test_symbol_limit(extractor, monkeypatch):

    monkeypatch.setattr(
        "app.parsers.symbol_extractor.MAX_SYMBOLS_PER_FILE",
        1
    )

    result = extract(
        extractor,
        "import os\nimport sys"
    )

    assert len(result.imports) == 1

    assert result.truncated is True


def test_scope_limit(extractor, monkeypatch):

    monkeypatch.setattr(
        "app.parsers.symbol_extractor.MAX_SCOPE_DEPTH",
        1
    )

    result = extract(
        extractor,
        "def outer():\n"
        "    def inner():\n"
        "        def deeper():\n"
        "            pass"
    )

    assert len(result.functions) == 2

    assert result.truncated is True


def test_deterministic_extraction(extractor):

    source = (
        "import os\n"
        "class User:\n"
        "    def save(self):\n"
        "        pass"
    )

    first = extract(extractor, source)

    second = extract(extractor, source)

    assert first.model_dump() == second.model_dump()