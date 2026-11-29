import pytest

from app.parsers.module_resolver import (
    PythonModuleResolver
)

from app.schemas.python_symbols import (
    ImportSymbol
)

from app.schemas.dependency_graph import (
    ImportCategory
)


@pytest.fixture
def resolver():

    instance = PythonModuleResolver()

    instance.build_index([
        "app/__init__.py",
        "app/main.py",
        "app/utils.py",
        "app/services/__init__.py",
        "app/services/user.py",
        "app/core/config.py"
    ])

    return instance


def make_import(
    module=None,
    imported_name=None,
    level=0,
    from_import=False
):

    return ImportSymbol(
        module=module,
        imported_name=imported_name,
        relative_level=level,
        is_from_import=from_import,
        is_star_import=imported_name == "*",
        line_number=1
    )


def test_module_index(resolver):

    assert "app.main" in resolver.module_index

    assert "app.utils" in resolver.module_index


def test_package_index(resolver):

    assert resolver.module_index["app"] == {
        "app/__init__.py"
    }


def test_absolute_import(resolver):

    result = resolver.resolve(
        "app/main.py",
        make_import("app.utils")
    )

    assert result.category == ImportCategory.INTERNAL

    assert result.target_path == "app/utils.py"


def test_from_module_import(resolver):

    result = resolver.resolve(
        "app/main.py",
        make_import(
            "app",
            "utils",
            from_import=True
        )
    )

    assert result.target_path == "app/utils.py"


def test_from_symbol_import(resolver):

    result = resolver.resolve(
        "app/main.py",
        make_import(
            "app.utils",
            "helper",
            from_import=True
        )
    )

    assert result.target_path == "app/utils.py"


def test_relative_import(resolver):

    result = resolver.resolve(
        "app/main.py",
        make_import(
            imported_name="utils",
            level=1,
            from_import=True
        )
    )

    assert result.target_path == "app/utils.py"


def test_parent_relative_import(resolver):

    result = resolver.resolve(
        "app/services/user.py",
        make_import(
            "core",
            "config",
            level=2,
            from_import=True
        )
    )

    assert result.target_path == "app/core/config.py"


def test_package_relative_import(resolver):

    result = resolver.resolve(
        "app/services/__init__.py",
        make_import(
            imported_name="user",
            level=1,
            from_import=True
        )
    )

    assert result.target_path == (
        "app/services/user.py"
    )


@pytest.mark.parametrize(
    "module",
    ["os", "sys", "json", "pathlib", "collections"]
)
def test_standard_library(resolver, module):

    result = resolver.resolve(
        "app/main.py",
        make_import(module)
    )

    assert result.category == (
        ImportCategory.STANDARD_LIBRARY
    )


@pytest.mark.parametrize(
    "module",
    ["fastapi", "sqlalchemy", "numpy", "pydantic"]
)
def test_external_import(resolver, module):

    result = resolver.resolve(
        "app/main.py",
        make_import(module)
    )

    assert result.category == ImportCategory.EXTERNAL


def test_missing_internal_module(resolver):

    result = resolver.resolve(
        "app/main.py",
        make_import("app.missing")
    )

    assert result.category == ImportCategory.UNRESOLVED


def test_invalid_relative_level(resolver):

    result = resolver.resolve(
        "app/main.py",
        make_import(
            "utils",
            level=5,
            from_import=True
        )
    )

    assert result.category == ImportCategory.UNRESOLVED


def test_backend_source_root():

    resolver = PythonModuleResolver()

    resolver.build_index([
        "backend/app/main.py",
        "backend/app/utils.py"
    ])

    result = resolver.resolve(
        "backend/app/main.py",
        make_import("app.utils")
    )

    assert result.target_path == "backend/app/utils.py"


def test_src_layout():

    resolver = PythonModuleResolver()

    resolver.build_index([
        "src/package/main.py",
        "src/package/utils.py"
    ])

    result = resolver.resolve(
        "src/package/main.py",
        make_import("package.utils")
    )

    assert result.target_path == "src/package/utils.py"


def test_ambiguous_import():

    resolver = PythonModuleResolver()

    resolver.build_index([
        "backend/app/utils.py",
        "src/app/utils.py",
        "main.py"
    ])

    result = resolver.resolve(
        "main.py",
        make_import("app.utils")
    )

    assert result.category == ImportCategory.AMBIGUOUS

    assert len(result.candidates) == 2

    assert result.target_path is None


def test_local_module_precedence():

    resolver = PythonModuleResolver()

    resolver.build_index([
        "main.py",
        "json.py"
    ])

    result = resolver.resolve(
        "main.py",
        make_import("json")
    )

    assert result.category == ImportCategory.INTERNAL


def test_star_import(resolver):

    result = resolver.resolve(
        "app/main.py",
        make_import(
            "app.utils",
            "*",
            from_import=True
        )
    )

    assert result.target_path == "app/utils.py"


def test_index_reset(resolver):

    resolver.build_index(["main.py"])

    assert "app.utils" not in resolver.module_index


def test_stub_file():

    resolver = PythonModuleResolver()

    resolver.build_index([
        "main.py",
        "types_example.pyi"
    ])

    result = resolver.resolve(
        "main.py",
        make_import("types_example")
    )

    assert result.target_path == "types_example.pyi"