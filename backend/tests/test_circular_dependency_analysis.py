import pytest

from app.metrics.circular_dependency_analysis import (
    CircularDependencyEngine,
)

from app.schemas.architecture import (
    InternalDependencyEdge,
    CircularDependencyType,
)


def edge(source, target, line=1):
    return InternalDependencyEdge(
        source_path=source,
        target_path=target,
        import_line=line,
    )


@pytest.fixture
def engine():
    return CircularDependencyEngine()


def test_empty_graph(engine):
    assert engine.analyze([], []) == []


def test_isolated_modules(engine):
    assert engine.analyze(
        ["a.py", "b.py"],
        [],
    ) == []


def test_acyclic_graph(engine):
    result = engine.analyze(
        ["a.py", "b.py", "c.py"],
        [
            edge("a.py", "b.py"),
            edge("b.py", "c.py"),
        ],
    )

    assert result == []


def test_direct_cycle(engine):
    result = engine.analyze(
        ["a.py", "b.py"],
        [
            edge("a.py", "b.py"),
            edge("b.py", "a.py"),
        ],
    )

    assert len(result) == 1

    component = result[0]

    assert component.modules == ["a.py", "b.py"]
    assert component.module_count == 2

    assert component.cycle_type == (
        CircularDependencyType.DIRECT
    )


def test_three_module_cycle(engine):
    result = engine.analyze(
        ["a.py", "b.py", "c.py"],
        [
            edge("a.py", "b.py"),
            edge("b.py", "c.py"),
            edge("c.py", "a.py"),
        ],
    )

    assert len(result) == 1
    assert result[0].module_count == 3

    assert result[0].cycle_type == (
        CircularDependencyType.MULTI_MODULE
    )


def test_overlapping_cycles(engine):
    result = engine.analyze(
        ["a.py", "b.py", "c.py"],
        [
            edge("a.py", "b.py"),
            edge("b.py", "a.py"),
            edge("b.py", "c.py"),
            edge("c.py", "b.py"),
        ],
    )

    assert len(result) == 1
    assert result[0].module_count == 3
    assert result[0].internal_edge_count == 4


def test_disconnected_cycles(engine):
    result = engine.analyze(
        ["a.py", "b.py", "c.py", "d.py"],
        [
            edge("a.py", "b.py"),
            edge("b.py", "a.py"),
            edge("c.py", "d.py"),
            edge("d.py", "c.py"),
        ],
    )

    assert len(result) == 2


def test_connected_separate_components(engine):
    result = engine.analyze(
        ["a.py", "b.py", "c.py", "d.py"],
        [
            edge("a.py", "b.py"),
            edge("b.py", "a.py"),
            edge("b.py", "c.py"),
            edge("c.py", "d.py"),
            edge("d.py", "c.py"),
        ],
    )

    assert len(result) == 2


def test_self_dependency_ignored(engine):
    result = engine.analyze(
        ["a.py"],
        [edge("a.py", "a.py")],
    )

    assert result == []


def test_duplicate_edges(engine):
    result = engine.analyze(
        ["a.py", "b.py"],
        [
            edge("a.py", "b.py", 10),
            edge("a.py", "b.py", 2),
            edge("b.py", "a.py"),
        ],
    )

    assert result[0].internal_edge_count == 2

    assert result[0].evidence_edges[0].import_line == 2


def test_unknown_endpoint(engine):
    result = engine.analyze(
        ["a.py"],
        [
            edge("a.py", "missing.py"),
            edge("missing.py", "a.py"),
        ],
    )

    assert result == []


def test_external_component_edges_excluded(engine):
    result = engine.analyze(
        ["a.py", "b.py", "c.py"],
        [
            edge("a.py", "b.py"),
            edge("b.py", "a.py"),
            edge("b.py", "c.py"),
        ],
    )

    assert result[0].modules == ["a.py", "b.py"]
    assert result[0].internal_edge_count == 2


def test_component_id_deterministic(engine):
    first = engine.create_component_id(
        ["a.py", "b.py"]
    )

    second = engine.create_component_id(
        ["b.py", "a.py"]
    )

    assert first == second


def test_distinct_component_ids(engine):
    first = engine.create_component_id(
        ["a.py", "b.py"]
    )

    second = engine.create_component_id(
        ["a.py", "c.py"]
    )

    assert first != second


def test_deterministic_component_order(engine):
    modules = [
        "a.py", "b.py", "c.py",
        "d.py", "e.py",
    ]

    edges = [
        edge("a.py", "b.py"),
        edge("b.py", "c.py"),
        edge("c.py", "a.py"),
        edge("d.py", "e.py"),
        edge("e.py", "d.py"),
    ]

    first = engine.analyze(modules, edges)

    second = engine.analyze(
        list(reversed(modules)),
        list(reversed(edges)),
    )

    assert first == second
    assert first[0].module_count == 3


def test_evidence_limit(engine, monkeypatch):
    monkeypatch.setattr(
        "app.metrics.circular_dependency_analysis."
        "MAX_CYCLE_EVIDENCE_EDGES",
        1,
    )

    result = engine.analyze(
        ["a.py", "b.py"],
        [
            edge("a.py", "b.py"),
            edge("b.py", "a.py"),
        ],
    )

    component = result[0]

    assert component.internal_edge_count == 2
    assert len(component.evidence_edges) == 1
    assert component.evidence_truncated is True


def test_large_acyclic_graph(engine):
    modules = [
        f"module_{index}.py"
        for index in range(1500)
    ]

    edges = [
        edge(modules[index], modules[index + 1])
        for index in range(len(modules) - 1)
    ]

    assert engine.analyze(modules, edges) == []


def test_large_circular_graph(engine):
    modules = [
        f"module_{index}.py"
        for index in range(1500)
    ]

    edges = [
        edge(
            modules[index],
            modules[(index + 1) % len(modules)],
        )
        for index in range(len(modules))
    ]

    result = engine.analyze(modules, edges)

    assert len(result) == 1
    assert result[0].module_count == 1500