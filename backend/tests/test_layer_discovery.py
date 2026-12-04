import ast

import pytest

from app.metrics.layer_discovery import (
    LayerDiscoveryEngine,
    LayerSignal,
    ModuleNameResolver,
    ImportLayerDetector,
)

from app.schemas.architecture import ApplicationLayer
from app.schemas.finding import FindingConfidence


@pytest.fixture
def engine():
    return LayerDiscoveryEngine()


@pytest.mark.parametrize(
    "path, expected",
    [
        ("app/api/users.py", ApplicationLayer.PRESENTATION),
        ("app/services/users.py", ApplicationLayer.APPLICATION),
        ("app/domain/users.py", ApplicationLayer.DOMAIN),
        ("app/database/users.py", ApplicationLayer.DATA_ACCESS),
        ("app/integrations/github.py", ApplicationLayer.INFRASTRUCTURE),
        ("app/config/base.py", ApplicationLayer.CONFIGURATION),
        ("app/utils/strings.py", ApplicationLayer.SHARED),
        ("tests/example.py", ApplicationLayer.TEST),
        ("main.py", ApplicationLayer.UNKNOWN),
    ],
)
def test_directory_classification(engine, path, expected):
    result = engine.discover(path, ast.parse("pass"))

    assert result.layer == expected


@pytest.mark.parametrize(
    "path, expected",
    [
        ("user_controller.py", ApplicationLayer.PRESENTATION),
        ("user_service.py", ApplicationLayer.APPLICATION),
        ("user_entity.py", ApplicationLayer.DOMAIN),
        ("user_repository.py", ApplicationLayer.DATA_ACCESS),
        ("github_client.py", ApplicationLayer.INFRASTRUCTURE),
        ("app_settings.py", ApplicationLayer.CONFIGURATION),
        ("string_utils.py", ApplicationLayer.SHARED),
        ("test_users.py", ApplicationLayer.TEST),
    ],
)
def test_filename_classification(engine, path, expected):
    result = engine.discover(path, ast.parse("pass"))

    assert result.layer == expected


@pytest.mark.parametrize(
    "source, expected",
    [
        ("class UserService: pass", ApplicationLayer.APPLICATION),
        ("class UserRepository: pass", ApplicationLayer.DATA_ACCESS),
        ("class UserController: pass", ApplicationLayer.PRESENTATION),
        ("class UserEntity: pass", ApplicationLayer.DOMAIN),
        ("class GitHubClient: pass", ApplicationLayer.INFRASTRUCTURE),
        ("class AppSettings: pass", ApplicationLayer.CONFIGURATION),
    ],
)
def test_class_evidence(engine, source, expected):
    result = engine.discover(
        "example.py",
        ast.parse(source),
    )

    assert result.layer == expected


def test_fastapi_route_detection(engine):
    source = """
from fastapi import APIRouter

router = APIRouter()

@router.get("/users")
def users():
    return []
"""

    result = engine.discover(
        "app/api/user_router.py",
        ast.parse(source),
    )

    assert result.layer == ApplicationLayer.PRESENTATION
    assert result.confidence == FindingConfidence.HIGH

    strategies = {
        evidence.strategy
        for evidence in result.evidence
    }

    assert "decorator" in strategies
    assert "import" in strategies


def test_async_route_detection(engine):
    source = """
from fastapi import FastAPI

app = FastAPI()

@app.get("/")
async def index():
    return {}
"""

    result = engine.discover(
        "main.py",
        ast.parse(source),
    )

    assert result.layer == ApplicationLayer.PRESENTATION


def test_flask_route_detection(engine):
    source = """
from flask import Flask

app = Flask(__name__)

@app.route("/")
def index():
    return "hello"
"""

    result = engine.discover(
        "main.py",
        ast.parse(source),
    )

    assert result.layer == ApplicationLayer.PRESENTATION


def test_import_only_is_insufficient(engine):
    result = engine.discover(
        "example.py",
        ast.parse("import requests"),
    )

    assert result.layer == ApplicationLayer.UNKNOWN
    assert result.confidence == FindingConfidence.LOW


def test_unrelated_decorator_ignored(engine):
    source = """
@cache.get("example")
def example():
    pass
"""

    result = engine.discover(
        "main.py",
        ast.parse(source),
    )

    assert result.layer == ApplicationLayer.UNKNOWN


def test_fake_framework_import_ignored(engine):
    result = engine.discover(
        "main.py",
        ast.parse("import fastapi_fake"),
    )

    assert result.layer == ApplicationLayer.UNKNOWN
    assert result.evidence == []


def test_relative_import_ignored():
    tree = ast.parse("from .fastapi import router")

    imports = ImportLayerDetector.extract_imports(tree)

    assert "fastapi" not in imports


def test_conflicting_layer_evidence(engine):
    result = engine.discover(
        "app/services/user_repository.py",
        ast.parse("pass"),
    )

    assert result.layer == ApplicationLayer.UNKNOWN


def test_test_directory_precedence(engine):
    result = engine.discover(
        "tests/services/user_service.py",
        ast.parse("class UserService: pass"),
    )

    assert result.layer == ApplicationLayer.TEST


def test_test_filename_precedence(engine):
    result = engine.discover(
        "app/services/test_users.py",
        ast.parse("class UserService: pass"),
    )

    assert result.layer == ApplicationLayer.TEST


def test_nearest_directory_precedence(engine):
    result = engine.discover(
        "app/services/repositories/users.py",
        ast.parse("pass"),
    )

    assert result.layer == ApplicationLayer.DATA_ACCESS


def test_high_confidence_combined_evidence(engine):
    result = engine.discover(
        "app/services/user_service.py",
        ast.parse("class UserService: pass"),
    )

    assert result.confidence == FindingConfidence.HIGH


def test_medium_confidence_directory(engine):
    result = engine.discover(
        "app/services/users.py",
        ast.parse("pass"),
    )

    assert result.confidence == FindingConfidence.MEDIUM


def test_repeated_classes_do_not_inflate_score(engine):
    source = """
class FirstService: pass
class SecondService: pass
class ThirdService: pass
"""

    result = engine.discover(
        "example.py",
        ast.parse(source),
    )

    assert result.layer == ApplicationLayer.APPLICATION
    assert result.confidence == FindingConfidence.MEDIUM


def test_signal_deduplication(engine):
    signal = LayerSignal(
        layer=ApplicationLayer.APPLICATION,
        strategy="directory",
        weight=4,
        description="Service directory",
    )

    unique = engine.deduplicate_signals(
        [signal, signal, signal]
    )

    assert len(unique) == 1

    scores = engine.calculate_scores(unique)

    assert scores[ApplicationLayer.APPLICATION] == 4


@pytest.mark.parametrize(
    "path, expected",
    [
        ("app/services/users.py", "app.services.users"),
        ("app/services/__init__.py", "app.services"),
        ("main.py", "main"),
        ("__init__.py", "__root__"),
        ("app\\services\\users.py", "app.services.users"),
    ],
)
def test_module_name_resolution(path, expected):
    assert ModuleNameResolver.resolve(path) == expected


def test_invalid_ast(engine):
    with pytest.raises(TypeError):
        engine.discover("main.py", None)


def test_invalid_path(engine):
    with pytest.raises(ValueError):
        engine.discover("", ast.parse("pass"))


def test_deterministic_classification(engine):
    tree = ast.parse("class UserService: pass")

    first = engine.discover(
        "app/services/user_service.py", tree
    )

    second = engine.discover(
        "app/services/user_service.py", tree
    )

    assert first.model_dump() == second.model_dump()