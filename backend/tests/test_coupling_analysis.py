import pytest

from app.metrics.coupling_analysis import CouplingAnalyzer

from app.schemas.architecture import (
    InternalDependencyEdge,
)


def edge(source, target, line=1):
    return InternalDependencyEdge(
        source_path=source,
        target_path=target,
        import_line=line,
    )


@pytest.fixture
def analyzer():
    return CouplingAnalyzer()


@pytest.mark.parametrize(
    "afferent, efferent, expected",
    [
        (3, 2, 0.4),
        (1, 1, 0.5),
        (5, 0, 0.0),
        (0, 5, 1.0),
        (0, 0, None),
        (2, 1, 0.3333),
    ],
)
def test_instability(
    analyzer,
    afferent,
    efferent,
    expected,
):
    assert analyzer.calculate_instability(
        afferent,
        efferent,
    ) == expected


def test_negative_coupling(analyzer):
    with pytest.raises(ValueError):
        analyzer.calculate_instability(-1, 2)


def test_outgoing_coupling(analyzer):
    result = analyzer.analyze(
        ["a.py", "b.py", "c.py"],
        [
            edge("a.py", "b.py"),
            edge("a.py", "c.py"),
        ],
    )

    assert result["a.py"].efferent_coupling == 2


def test_incoming_coupling(analyzer):
    result = analyzer.analyze(
        ["a.py", "b.py", "c.py"],
        [
            edge("a.py", "c.py"),
            edge("b.py", "c.py"),
        ],
    )

    assert result["c.py"].afferent_coupling == 2


def test_duplicate_edges(analyzer):
    result = analyzer.analyze(
        ["a.py", "b.py"],
        [
            edge("a.py", "b.py", 1),
            edge("a.py", "b.py", 5),
        ],
    )

    assert result["a.py"].efferent_coupling == 1
    assert result["b.py"].afferent_coupling == 1


def test_self_dependency(analyzer):
    result = analyzer.analyze(
        ["a.py"],
        [edge("a.py", "a.py")],
    )

    assert result["a.py"].efferent_coupling == 0
    assert result["a.py"].afferent_coupling == 0


def test_unknown_target(analyzer):
    result = analyzer.analyze(
        ["a.py"],
        [edge("a.py", "missing.py")],
    )

    assert result["a.py"].efferent_coupling == 0


def test_unknown_source(analyzer):
    result = analyzer.analyze(
        ["a.py"],
        [edge("missing.py", "a.py")],
    )

    assert result["a.py"].afferent_coupling == 0


def test_bidirectional_dependencies(analyzer):
    result = analyzer.analyze(
        ["a.py", "b.py"],
        [
            edge("a.py", "b.py"),
            edge("b.py", "a.py"),
        ],
    )

    assert result["a.py"].instability == 0.5
    assert result["b.py"].instability == 0.5


def test_isolated_module(analyzer):
    result = analyzer.analyze(["a.py"], [])

    assert result["a.py"].instability is None


def test_empty_modules(analyzer):
    assert analyzer.analyze([], []) == {}


def test_duplicate_module_paths(analyzer):
    result = analyzer.analyze(
        ["a.py", "a.py"],
        [],
    )

    assert len(result) == 1


def test_deterministic_order(analyzer):
    result = analyzer.analyze(
        ["c.py", "b.py", "a.py"],
        [
            edge("a.py", "c.py"),
            edge("a.py", "b.py"),
        ],
    )

    assert list(result) == [
        "a.py",
        "b.py",
        "c.py",
    ]

    assert result["a.py"].outgoing_modules == [
        "b.py",
        "c.py",
    ]