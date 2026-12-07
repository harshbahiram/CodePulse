import pytest

from app.metrics.layer_dependency_analysis import (
    LayerDependencyAnalyzer,
    DependencyEvaluationStatus,
)

from app.schemas.architecture import (
    ApplicationLayer,
    InternalDependencyEdge,
    ModuleLayerClassification,
)

from app.schemas.finding import FindingConfidence


def make_classification(
    path,
    layer,
    confidence=FindingConfidence.HIGH,
):
    return ModuleLayerClassification(
        module_name=path.removesuffix(".py").replace("/", "."),
        file_path=path,
        layer=ApplicationLayer(layer),
        confidence=confidence,
    )


@pytest.fixture
def analyzer():
    return LayerDependencyAnalyzer()


@pytest.mark.parametrize(
    "source_layer, target_layer",
    [
        ("domain", "presentation"),
        ("domain", "application"),
        ("domain", "data_access"),
        ("domain", "infrastructure"),
        ("data_access", "presentation"),
        ("data_access", "application"),
        ("application", "presentation"),
        ("infrastructure", "presentation"),
    ],
)
def test_restricted_dependencies(
    analyzer,
    source_layer,
    target_layer,
):
    source = make_classification(
        "source.py", source_layer
    )

    target = make_classification(
        "target.py", target_layer
    )

    index = analyzer.build_classification_index(
        [source, target]
    )

    result = analyzer.evaluate(
        InternalDependencyEdge(
            source_path="source.py",
            target_path="target.py",
        ),
        index,
    )

    assert result.status == DependencyEvaluationStatus.VIOLATION


@pytest.mark.parametrize(
    "source_layer, target_layer",
    [
        ("presentation", "application"),
        ("application", "domain"),
        ("application", "data_access"),
        ("data_access", "domain"),
        ("infrastructure", "domain"),
        ("domain", "domain"),
        ("application", "shared"),
    ],
)
def test_permitted_dependencies(
    analyzer,
    source_layer,
    target_layer,
):
    index = analyzer.build_classification_index([
        make_classification("source.py", source_layer),
        make_classification("target.py", target_layer),
    ])

    result = analyzer.evaluate(
        InternalDependencyEdge(
            source_path="source.py",
            target_path="target.py",
        ),
        index,
    )

    assert result.status == DependencyEvaluationStatus.PERMITTED


@pytest.mark.parametrize(
    "source_layer, target_layer",
    [
        ("unknown", "presentation"),
        ("domain", "unknown"),
        ("test", "presentation"),
        ("domain", "test"),
    ],
)
def test_excluded_layers(
    analyzer,
    source_layer,
    target_layer,
):
    index = analyzer.build_classification_index([
        make_classification("source.py", source_layer),
        make_classification("target.py", target_layer),
    ])

    result = analyzer.evaluate(
        InternalDependencyEdge(
            source_path="source.py",
            target_path="target.py",
        ),
        index,
    )

    assert result.status == DependencyEvaluationStatus.SKIPPED


def test_missing_classification(analyzer):
    result = analyzer.evaluate(
        InternalDependencyEdge(
            source_path="source.py",
            target_path="target.py",
        ),
        {},
    )

    assert result.status == DependencyEvaluationStatus.SKIPPED


def test_self_dependency(analyzer):
    index = analyzer.build_classification_index([
        make_classification("source.py", "domain"),
    ])

    result = analyzer.evaluate(
        InternalDependencyEdge(
            source_path="source.py",
            target_path="source.py",
        ),
        index,
    )

    assert result.status == DependencyEvaluationStatus.SKIPPED


def test_low_confidence_dependency(analyzer):
    index = analyzer.build_classification_index([
        make_classification(
            "source.py",
            "domain",
            FindingConfidence.LOW,
        ),
        make_classification("target.py", "presentation"),
    ])

    result = analyzer.evaluate(
        InternalDependencyEdge(
            source_path="source.py",
            target_path="target.py",
        ),
        index,
    )

    assert result.status == DependencyEvaluationStatus.SKIPPED


def test_confidence_propagation(analyzer):
    index = analyzer.build_classification_index([
        make_classification("source.py", "domain"),
        make_classification(
            "target.py",
            "presentation",
            FindingConfidence.MEDIUM,
        ),
    ])

    result = analyzer.evaluate(
        InternalDependencyEdge(
            source_path="source.py",
            target_path="target.py",
        ),
        index,
    )

    assert result.status == DependencyEvaluationStatus.VIOLATION
    assert result.confidence == FindingConfidence.MEDIUM


def test_duplicate_classifications(analyzer):
    classification = make_classification(
        "source.py", "domain"
    )

    with pytest.raises(ValueError):
        analyzer.build_classification_index([
            classification,
            classification,
        ])


def test_dependency_deduplication(analyzer):
    edges = [
        InternalDependencyEdge(
            source_path="source.py",
            target_path="target.py",
            import_line=10,
        ),
        InternalDependencyEdge(
            source_path="source.py",
            target_path="target.py",
            import_line=3,
        ),
    ]

    unique = analyzer.deduplicate_edges(edges)

    assert len(unique) == 1
    assert unique[0].import_line == 3


def test_reverse_dependencies_are_distinct(analyzer):
    edges = [
        InternalDependencyEdge(
            source_path="a.py",
            target_path="b.py",
        ),
        InternalDependencyEdge(
            source_path="b.py",
            target_path="a.py",
        ),
    ]

    assert len(analyzer.deduplicate_edges(edges)) == 2


def test_deterministic_edge_order(analyzer):
    edges = [
        InternalDependencyEdge(
            source_path="z.py",
            target_path="a.py",
        ),
        InternalDependencyEdge(
            source_path="a.py",
            target_path="b.py",
        ),
    ]

    result = analyzer.deduplicate_edges(edges)

    assert result[0].source_path == "a.py"
    assert result[1].source_path == "z.py"