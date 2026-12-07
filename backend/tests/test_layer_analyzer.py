from unittest.mock import Mock

import pytest

from pydantic import ValidationError

from app.analyzers.architecture.layer_analyzer import (
    ApplicationLayerAnalyzer,
)

from app.schemas.architecture import (
    ApplicationLayer,
    LayerDiscoveryStatistics,
)

from app.schemas.intelligence import AnalysisStatus

from test_code_quality_analyzer import make_context


@pytest.fixture
def analyzer():
    return ApplicationLayerAnalyzer()


@pytest.fixture
def context():
    return make_context({
        "app/api/user_router.py": (
            "from fastapi import APIRouter\n"
            "router = APIRouter()\n"
        ),
        "app/services/user_service.py": (
            "class UserService: pass\n"
        ),
        "app/domain/user.py": (
            "class UserEntity: pass\n"
        ),
        "app/database/user_repository.py": (
            "class UserRepository: pass\n"
        ),
        "app/integrations/github_client.py": (
            "import httpx\n"
            "class GitHubClient: pass\n"
        ),
        "app/utils/strings.py": (
            "def normalize(value):\n"
            "    return value.strip()\n"
        ),
        "tests/test_users.py": (
            "def test_example():\n"
            "    assert True\n"
        ),
        "main.py": "pass\n",
    })


def test_analyzer_name(analyzer):
    assert analyzer.name == "application_layer_analyzer"


def test_repository_classification(analyzer, context):
    result = analyzer.analyze(context)

    assert result.status == AnalysisStatus.SUCCESS

    assert len(result.classifications) == 8

    assert result.statistics.classified_modules == 7
    assert result.statistics.unknown_modules == 1


def test_layer_distribution(analyzer, context):
    result = analyzer.analyze(context)

    distribution = result.statistics.layer_distribution

    assert distribution[ApplicationLayer.PRESENTATION] == 1
    assert distribution[ApplicationLayer.APPLICATION] == 1
    assert distribution[ApplicationLayer.DOMAIN] == 1
    assert distribution[ApplicationLayer.DATA_ACCESS] == 1
    assert distribution[ApplicationLayer.INFRASTRUCTURE] == 1
    assert distribution[ApplicationLayer.SHARED] == 1
    assert distribution[ApplicationLayer.TEST] == 1
    assert distribution[ApplicationLayer.UNKNOWN] == 1


def test_confidence_statistics(analyzer, context):
    result = analyzer.analyze(context)

    stats = result.statistics

    assert stats.high_confidence_modules == 6
    assert stats.medium_confidence_modules == 1
    assert stats.low_confidence_modules == 1


def test_empty_repository(analyzer):
    result = analyzer.analyze(make_context({}))

    assert result.status == AnalysisStatus.SKIPPED
    assert result.classifications == []


def test_non_python_repository(analyzer):
    context = make_context({
        "README.md": "# Example",
        "index.js": "console.log('hello');",
    })

    result = analyzer.analyze(context)

    assert result.status == AnalysisStatus.SKIPPED


def test_invalid_python_source(analyzer):
    context = make_context({
        "app/services/valid.py": "pass",
        "app/services/invalid.py": "def broken(",
    })

    result = analyzer.analyze(context)

    assert result.status == AnalysisStatus.PARTIAL
    assert result.statistics.analyzed_files == 1
    assert result.statistics.failed_files == 1


def test_all_python_sources_invalid(analyzer):
    context = make_context({
        "main.py": "def broken(",
    })

    result = analyzer.analyze(context)

    assert result.status == AnalysisStatus.FAILED
    assert result.error_message is not None


def test_tree_truncated(analyzer):
    context = make_context(
        {"app/services/users.py": "pass"},
        truncated=True,
    )

    result = analyzer.analyze(context)

    assert result.status == AnalysisStatus.PARTIAL
    assert result.tree_truncated is True


def test_file_limit(analyzer, context, monkeypatch):
    monkeypatch.setattr(
        "app.analyzers.architecture.layer_analyzer."
        "MAX_ARCHITECTURE_ANALYZED_FILES",
        2,
    )

    result = analyzer.analyze(context)

    assert result.status == AnalysisStatus.PARTIAL
    assert result.analysis_limit_reached is True

    assert result.statistics.analyzed_files == 2
    assert result.statistics.skipped_files == 6


def test_byte_limit(analyzer, context, monkeypatch):
    monkeypatch.setattr(
        "app.analyzers.architecture.layer_analyzer."
        "MAX_ARCHITECTURE_TOTAL_BYTES",
        0,
    )

    result = analyzer.analyze(context)

    assert result.status == AnalysisStatus.SKIPPED
    assert result.analysis_limit_reached is True
    assert result.statistics.skipped_files == 8


def test_classification_failure(analyzer, context):
    analyzer.discovery_engine.discover = Mock(
        side_effect=RuntimeError("Synthetic failure")
    )

    result = analyzer.analyze(context)

    assert result.status == AnalysisStatus.FAILED
    assert result.statistics.failed_files == 8

    assert "Synthetic failure" not in result.model_dump_json()


def test_reuse_parsed_ast(analyzer, context):
    ast_report, parsed_files = (
        analyzer.ast_analyzer.analyze_with_trees(context)
    )

    analyzer.ast_analyzer.analyze_with_trees = Mock(
        side_effect=AssertionError("Unexpected AST parsing")
    )

    result = analyzer.analyze_parsed(
        ast_report,
        parsed_files,
    )

    assert result.statistics.analyzed_files == 8


def test_serialization(analyzer, context):
    result = analyzer.analyze(context)

    data = result.model_dump(mode="json")

    assert "classifications" in data
    assert "statistics" in data

    assert data["statistics"]["analyzed_files"] == 8


def test_deterministic_order(analyzer, context):
    first = analyzer.analyze(context)
    second = analyzer.analyze(context)

    first_paths = [
        item.file_path for item in first.classifications
    ]

    second_paths = [
        item.file_path for item in second.classifications
    ]

    assert first_paths == sorted(first_paths)
    assert first_paths == second_paths


def test_invalid_statistics():
    with pytest.raises(ValidationError):
        LayerDiscoveryStatistics(
            total_candidate_files=5,
            analyzed_files=2,
        )


def test_invalid_layer_distribution():
    with pytest.raises(ValidationError):
        LayerDiscoveryStatistics(
            total_candidate_files=1,
            analyzed_files=1,
            classified_modules=1,
            medium_confidence_modules=1,
            layer_distribution={
                ApplicationLayer.APPLICATION: 2,
            },
        )