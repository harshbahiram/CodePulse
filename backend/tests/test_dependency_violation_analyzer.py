import pytest

from pydantic import ValidationError

from app.analyzers.architecture.layer_analyzer import (
    ApplicationLayerAnalyzer,
)

from app.analyzers.architecture.dependency_violation_analyzer import (
    ArchitecturalDependencyViolationAnalyzer,
)

from app.schemas.architecture import (
    InternalDependencyEdge,
    LayerDependencyStatistics,
    LayerDiscoveryResult,
    ApplicationLayer,
)

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity,
)

from app.schemas.intelligence import AnalysisStatus

from test_code_quality_analyzer import make_context


@pytest.fixture
def analyzer():
    return ArchitecturalDependencyViolationAnalyzer(
        policy_enabled=True
    )


@pytest.fixture
def layer_result():
    context = make_context({
        "app/domain/user_entity.py": (
            "class UserEntity: pass"
        ),
        "app/api/user_controller.py": (
            "class UserController: pass"
        ),
        "app/services/user_service.py": (
            "class UserService: pass"
        ),
        "app/database/user_repository.py": (
            "class UserRepository: pass"
        ),
        "main.py": "pass",
    })

    return ApplicationLayerAnalyzer().analyze(context)


@pytest.fixture
def edges():
    return [
        InternalDependencyEdge(
            source_path="app/domain/user_entity.py",
            target_path="app/api/user_controller.py",
            import_line=1,
        ),
        InternalDependencyEdge(
            source_path="app/api/user_controller.py",
            target_path="app/services/user_service.py",
            import_line=1,
        ),
        InternalDependencyEdge(
            source_path="app/services/user_service.py",
            target_path="app/domain/user_entity.py",
            import_line=1,
        ),
    ]


def test_analyzer_name(analyzer):
    assert analyzer.name == (
        "architectural_dependency_violation_analyzer"
    )


def test_policy_disabled_by_default(layer_result, edges):
    analyzer = ArchitecturalDependencyViolationAnalyzer()

    result = analyzer.analyze(layer_result, edges)

    assert result.status == AnalysisStatus.SKIPPED
    assert result.findings == []
    assert result.statistics.skipped_dependencies == 3


def test_violation_detection(analyzer, layer_result, edges):
    result = analyzer.analyze(layer_result, edges)

    assert result.status == AnalysisStatus.SUCCESS
    assert len(result.findings) == 1

    finding = result.findings[0]

    assert finding.rule_id == "ARCH-001"
    assert finding.category == FindingCategory.ARCHITECTURE
    assert finding.finding_type == FindingType.LAYER_VIOLATION
    assert finding.severity == FindingSeverity.HIGH


def test_dependency_statistics(analyzer, layer_result, edges):
    result = analyzer.analyze(layer_result, edges)

    stats = result.statistics

    assert stats.total_dependencies == 3
    assert stats.evaluated_dependencies == 3
    assert stats.permitted_dependencies == 2
    assert stats.violating_dependencies == 1
    assert stats.skipped_dependencies == 0
    assert stats.total_findings == 1


def test_architecture_metadata(analyzer, layer_result, edges):
    result = analyzer.analyze(layer_result, edges)

    metadata = result.findings[0].architecture

    assert metadata.source_layer == ApplicationLayer.DOMAIN
    assert metadata.target_layer == ApplicationLayer.PRESENTATION


def test_related_location(analyzer, layer_result, edges):
    result = analyzer.analyze(layer_result, edges)

    finding = result.findings[0]

    assert finding.location.file_path == (
        "app/domain/user_entity.py"
    )

    assert finding.related_locations[0].file_path == (
        "app/api/user_controller.py"
    )


def test_medium_severity_violation(analyzer, layer_result):
    edges = [
        InternalDependencyEdge(
            source_path="app/services/user_service.py",
            target_path="app/api/user_controller.py",
        )
    ]

    result = analyzer.analyze(layer_result, edges)

    assert result.findings[0].severity == FindingSeverity.MEDIUM


def test_permitted_dependencies_only(
    analyzer, layer_result, edges
):
    result = analyzer.analyze(layer_result, edges[1:])

    assert result.status == AnalysisStatus.SUCCESS
    assert result.findings == []
    assert result.statistics.permitted_dependencies == 2


def test_empty_dependencies(analyzer, layer_result):
    result = analyzer.analyze(layer_result, [])

    assert result.status == AnalysisStatus.SKIPPED
    assert result.statistics.total_dependencies == 0


def test_unknown_layer(analyzer, layer_result, edges):
    edges.append(
        InternalDependencyEdge(
            source_path="main.py",
            target_path="app/api/user_controller.py",
        )
    )

    result = analyzer.analyze(layer_result, edges)

    assert result.status == AnalysisStatus.PARTIAL
    assert result.statistics.skipped_dependencies == 1


def test_missing_target(analyzer, layer_result):
    result = analyzer.analyze(
        layer_result,
        [
            InternalDependencyEdge(
                source_path="app/domain/user_entity.py",
                target_path="missing.py",
            )
        ],
    )

    assert result.status == AnalysisStatus.SKIPPED
    assert result.statistics.skipped_dependencies == 1


def test_duplicate_dependencies(analyzer, layer_result, edges):
    result = analyzer.analyze(
        layer_result,
        edges + edges,
    )

    assert result.statistics.total_dependencies == 3
    assert len(result.findings) == 1


def test_incomplete_graph(analyzer, layer_result, edges):
    result = analyzer.analyze(
        layer_result,
        edges,
        dependency_graph_incomplete=True,
    )

    assert result.status == AnalysisStatus.PARTIAL
    assert result.dependency_graph_incomplete is True


def test_dependency_limit(
    analyzer, layer_result, edges, monkeypatch
):
    monkeypatch.setattr(
        "app.analyzers.architecture."
        "dependency_violation_analyzer."
        "MAX_LAYER_DEPENDENCY_EDGES",
        1,
    )

    result = analyzer.analyze(layer_result, edges)

    assert result.analysis_limit_reached is True
    assert result.statistics.evaluated_dependencies == 1
    assert result.statistics.skipped_dependencies == 2


def test_finding_limit(
    analyzer, layer_result, edges, monkeypatch
):
    monkeypatch.setattr(
        "app.analyzers.architecture."
        "dependency_violation_analyzer."
        "MAX_LAYER_VIOLATION_FINDINGS",
        0,
    )

    result = analyzer.analyze(layer_result, edges)

    assert result.findings_truncated is True
    assert result.findings == []
    assert result.statistics.violating_dependencies == 1
    assert result.status == AnalysisStatus.PARTIAL


def test_failed_layer_discovery(analyzer, edges):
    layer_result = LayerDiscoveryResult(
        analyzer_name="application_layer_analyzer",
        status=AnalysisStatus.FAILED,
        error_message="Synthetic failure",
    )

    result = analyzer.analyze(layer_result, edges)

    assert result.status == AnalysisStatus.FAILED
    assert result.error_message is not None


def test_deterministic_fingerprint(
    analyzer, layer_result, edges
):
    first = analyzer.analyze(layer_result, edges)
    second = analyzer.analyze(layer_result, list(reversed(edges)))

    assert first.findings[0].fingerprint == (
        second.findings[0].fingerprint
    )


def test_serialization(analyzer, layer_result, edges):
    result = analyzer.analyze(layer_result, edges)

    data = result.model_dump(mode="json")

    assert data["findings"][0]["rule_id"] == "ARCH-001"
    assert data["statistics"]["violating_dependencies"] == 1


def test_invalid_statistics():
    with pytest.raises(ValidationError):
        LayerDependencyStatistics(
            total_dependencies=5,
            evaluated_dependencies=2,
        )