import pytest

from pydantic import ValidationError

from app.analyzers.architecture.circular_dependency_analyzer import (
    CircularDependencyAnalyzer,
)

from app.schemas.architecture import (
    InternalDependencyEdge,
    CircularDependencyStatistics,
)

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity,
)

from app.schemas.intelligence import AnalysisStatus


def edge(source, target, line=1):
    return InternalDependencyEdge(
        source_path=source,
        target_path=target,
        import_line=line,
    )


@pytest.fixture
def analyzer():
    return CircularDependencyAnalyzer()


@pytest.fixture
def direct_edges():
    return [
        edge("a.py", "b.py", 3),
        edge("b.py", "a.py", 5),
    ]


@pytest.fixture
def multi_edges():
    return [
        edge("a.py", "b.py"),
        edge("b.py", "c.py"),
        edge("c.py", "a.py"),
    ]


def test_analyzer_name(analyzer):
    assert analyzer.name == (
        "circular_dependency_analyzer"
    )


def test_direct_cycle_finding(
    analyzer,
    direct_edges,
):
    result = analyzer.analyze(
        ["a.py", "b.py"],
        direct_edges,
    )

    assert result.status == AnalysisStatus.SUCCESS
    assert len(result.findings) == 1

    finding = result.findings[0]

    assert finding.rule_id == "ARCH-006"
    assert finding.severity == FindingSeverity.MEDIUM
    assert finding.category == FindingCategory.ARCHITECTURE

    assert finding.finding_type == (
        FindingType.CIRCULAR_DEPENDENCY
    )


def test_multi_module_finding(
    analyzer,
    multi_edges,
):
    result = analyzer.analyze(
        ["a.py", "b.py", "c.py"],
        multi_edges,
    )

    assert len(result.findings) == 1
    assert result.findings[0].rule_id == "ARCH-007"

    assert result.findings[0].severity == (
        FindingSeverity.HIGH
    )


def test_direct_cycle_statistics(
    analyzer,
    direct_edges,
):
    result = analyzer.analyze(
        ["a.py", "b.py"],
        direct_edges,
    )

    stats = result.statistics

    assert stats.total_modules == 2
    assert stats.analyzed_modules == 2
    assert stats.total_dependencies == 2
    assert stats.analyzed_dependencies == 2

    assert stats.total_components == 1
    assert stats.direct_cycles == 1
    assert stats.multi_module_cycles == 0

    assert stats.affected_modules == 2
    assert stats.largest_component_size == 2


def test_no_cycles(analyzer):
    result = analyzer.analyze(
        ["a.py", "b.py"],
        [edge("a.py", "b.py")],
    )

    assert result.status == AnalysisStatus.SUCCESS
    assert result.findings == []
    assert result.statistics.total_components == 0


def test_empty_repository(analyzer):
    result = analyzer.analyze([], [])

    assert result.status == AnalysisStatus.SKIPPED


def test_isolated_modules(analyzer):
    result = analyzer.analyze(
        ["a.py", "b.py"],
        [],
    )

    assert result.status == AnalysisStatus.SUCCESS
    assert result.statistics.analyzed_modules == 2


def test_finding_location(
    analyzer,
    direct_edges,
):
    result = analyzer.analyze(
        ["a.py", "b.py"],
        direct_edges,
    )

    finding = result.findings[0]

    assert finding.location.file_path == "a.py"
    assert finding.location.start_line == 3

    assert finding.related_locations[0].file_path == "b.py"


def test_incomplete_graph(
    analyzer,
    direct_edges,
):
    result = analyzer.analyze(
        ["a.py", "b.py"],
        direct_edges,
        dependency_graph_incomplete=True,
    )

    assert result.status == AnalysisStatus.PARTIAL
    assert result.dependency_graph_incomplete is True
    assert len(result.findings) == 1


def test_missing_endpoint(analyzer):
    result = analyzer.analyze(
        ["a.py"],
        [edge("a.py", "missing.py")],
    )

    assert result.status == AnalysisStatus.PARTIAL
    assert result.statistics.skipped_dependencies == 1


def test_self_dependency(analyzer):
    result = analyzer.analyze(
        ["a.py"],
        [edge("a.py", "a.py")],
    )

    assert result.findings == []
    assert result.statistics.skipped_dependencies == 1


def test_duplicate_edges(
    analyzer,
    direct_edges,
):
    result = analyzer.analyze(
        ["a.py", "b.py"],
        direct_edges + direct_edges,
    )

    assert result.statistics.total_dependencies == 2
    assert len(result.findings) == 1


def test_module_limit(
    analyzer,
    multi_edges,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.analyzers.architecture."
        "circular_dependency_analyzer."
        "MAX_CIRCULAR_DEPENDENCY_MODULES",
        2,
    )

    result = analyzer.analyze(
        ["a.py", "b.py", "c.py"],
        multi_edges,
    )

    assert result.analysis_limit_reached is True
    assert result.statistics.analyzed_modules == 2
    assert result.statistics.skipped_modules == 1
    assert result.status == AnalysisStatus.PARTIAL


def test_dependency_limit(
    analyzer,
    direct_edges,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.analyzers.architecture."
        "circular_dependency_analyzer."
        "MAX_CIRCULAR_DEPENDENCY_EDGES",
        1,
    )

    result = analyzer.analyze(
        ["a.py", "b.py"],
        direct_edges,
    )

    assert result.analysis_limit_reached is True
    assert result.statistics.analyzed_dependencies == 1
    assert result.statistics.skipped_dependencies == 1


def test_finding_limit(
    analyzer,
    direct_edges,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.analyzers.architecture."
        "circular_dependency_analyzer."
        "MAX_CIRCULAR_DEPENDENCY_FINDINGS",
        0,
    )

    result = analyzer.analyze(
        ["a.py", "b.py"],
        direct_edges,
    )

    assert result.findings == []
    assert result.findings_truncated is True
    assert result.statistics.total_components == 1
    assert result.status == AnalysisStatus.PARTIAL


def test_multiple_components(analyzer):
    result = analyzer.analyze(
        ["a.py", "b.py", "c.py", "d.py", "e.py"],
        [
            edge("a.py", "b.py"),
            edge("b.py", "a.py"),
            edge("c.py", "d.py"),
            edge("d.py", "e.py"),
            edge("e.py", "c.py"),
        ],
    )

    stats = result.statistics

    assert stats.total_components == 2
    assert stats.direct_cycles == 1
    assert stats.multi_module_cycles == 1
    assert stats.affected_modules == 5
    assert stats.largest_component_size == 3


def test_severity_order(analyzer):
    result = analyzer.analyze(
        ["a.py", "b.py", "c.py", "d.py", "e.py"],
        [
            edge("a.py", "b.py"),
            edge("b.py", "a.py"),
            edge("c.py", "d.py"),
            edge("d.py", "e.py"),
            edge("e.py", "c.py"),
        ],
    )

    assert result.findings[0].rule_id == "ARCH-007"
    assert result.findings[1].rule_id == "ARCH-006"


def test_deterministic_fingerprint(
    analyzer,
    direct_edges,
):
    first = analyzer.analyze(
        ["a.py", "b.py"],
        direct_edges,
    )

    second = analyzer.analyze(
        ["b.py", "a.py"],
        list(reversed(direct_edges)),
    )

    assert first.findings[0].fingerprint == (
        second.findings[0].fingerprint
    )


def test_serialization(
    analyzer,
    direct_edges,
):
    result = analyzer.analyze(
        ["a.py", "b.py"],
        direct_edges,
    )

    data = result.model_dump(mode="json")

    assert data["components"][0]["cycle_type"] == "direct"
    assert data["statistics"]["direct_cycles"] == 1
    assert data["findings"][0]["rule_id"] == "ARCH-006"


def test_invalid_statistics():
    with pytest.raises(ValidationError):
        CircularDependencyStatistics(
            total_modules=5,
            analyzed_modules=2,
        )