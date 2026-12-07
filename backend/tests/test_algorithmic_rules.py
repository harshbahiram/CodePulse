import pytest

from app.analyzers.performance.performance_analyzer import (
    PerformanceAnalyzer,
)

from app.rules.performance.default_registry import (
    create_default_performance_registry,
)

from app.schemas.finding import (
    FindingCategory,
    FindingSeverity,
    FindingConfidence,
)

from app.schemas.performance import (
    PerformanceFinding,
    PerformanceDimension,
    ComplexityEstimate,
)

from app.schemas.intelligence import AnalysisStatus

from test_code_quality_analyzer import make_context


@pytest.fixture
def analyzer():
    return PerformanceAnalyzer()


def scan(analyzer, source):
    return analyzer.analyze(
        make_context({
            "app/example.py": source,
        })
    )


def test_registered_rules():
    registry = create_default_performance_registry()

    registered = {rule.metadata.rule_id for rule in registry.get_all_rules()}
    assert {
        "PERF-001", "PERF-002", "PERF-003", "PERF-004", "PERF-005", "PERF-006",
    } <= registered


@pytest.mark.parametrize(
    "source,expected_rule",
    [
        (
            """
for a in items:
    for b in items:
        process(a, b)
""",
            "PERF-001",
        ),
        (
            """
for a in items:
    for b in items:
        for c in items:
            process(a, b, c)
""",
            "PERF-002",
        ),
        (
            """
allowed = [1, 2, 3]

for item in items:
    if item in allowed:
        process(item)
""",
            "PERF-003",
        ),
        (
            """
for item in items:
    result = sorted(values)
""",
            "PERF-004",
        ),
        (
            """
for item in items:
    result = sum(values)
""",
            "PERF-005",
        ),
        (
            """
result = ""

for item in items:
    result += str(item)
""",
            "PERF-006",
        ),
    ],
)
def test_individual_rules(
    analyzer,
    source,
    expected_rule,
):
    result = scan(analyzer, source)

    rule_ids = {
        finding.rule_id
        for finding in result.findings
    }

    assert expected_rule in rule_ids

    assert result.status == AnalysisStatus.SUCCESS


def test_clean_source(analyzer):
    result = scan(
        analyzer,
        """
allowed = {1, 2, 3}

for item in items:
    if item in allowed:
        process(item)
""",
    )

    assert result.status == AnalysisStatus.SUCCESS
    assert result.findings == []


def test_performance_finding_type(analyzer):
    result = scan(
        analyzer,
        """
for item in items:
    result = sorted(values)
""",
    )

    finding = result.findings[0]

    assert isinstance(
        finding,
        PerformanceFinding,
    )

    assert finding.category == (
        FindingCategory.PERFORMANCE
    )


def test_high_severity_rule(analyzer):
    result = scan(
        analyzer,
        """
for a in items:
    for b in items:
        for c in items:
            process(a, b, c)
""",
    )

    finding = next(
        finding
        for finding in result.findings
        if finding.rule_id == "PERF-002"
    )

    assert finding.severity == FindingSeverity.HIGH


def test_sorting_confidence(analyzer):
    result = scan(
        analyzer,
        """
for item in items:
    result = sorted(values)
""",
    )

    assert result.findings[0].confidence == (
        FindingConfidence.LOW
    )


def test_complexity_not_overclaimed(analyzer):
    result = scan(
        analyzer,
        """
for a in first:
    for b in second:
        process(a, b)
""",
    )

    assert (
        result.findings[0]
        .performance
        .estimated_time_complexity
        == ComplexityEstimate.UNKNOWN
    )


def test_runtime_verification_required(analyzer):
    result = scan(
        analyzer,
        """
for item in items:
    result = sorted(values)
""",
    )

    assert (
        result.findings[0]
        .performance
        .requires_runtime_verification
        is True
    )


def test_redundancy_dimension(analyzer):
    result = scan(
        analyzer,
        """
for item in items:
    result = sum(values)
""",
    )

    assert result.findings[0].performance.dimension == (
        PerformanceDimension.REDUNDANCY
    )


def test_multiple_findings(analyzer):
    result = scan(
        analyzer,
        """
allowed = [1, 2, 3]
text = ""

for a in items:
    for b in items:
        for c in items:
            process(a, b, c)

    if a in allowed:
        process(a)

    ordered = sorted(values)
    total = sum(values)
    text += str(a)
""",
    )

    assert {
        finding.rule_id
        for finding in result.findings
    } == {
        "PERF-001",
        "PERF-002",
        "PERF-003",
        "PERF-004",
        "PERF-005",
        "PERF-006",
    }

    assert result.statistics.total_findings == 6


def test_statistics(analyzer):
    result = scan(
        analyzer,
        """
for item in items:
    a = sorted(values)
    b = sum(values)
""",
    )

    assert result.statistics.total_findings == 2

    assert result.statistics.dimension_counts == {
        "redundancy": 2,
    }

    assert result.statistics.rule_counts == {
        "PERF-004": 1,
        "PERF-005": 1,
    }


def test_deterministic_fingerprints(analyzer):
    source = """
for item in items:
    result = sorted(values)
"""

    first = scan(analyzer, source)
    second = scan(analyzer, source)

    assert first.findings[0].fingerprint == (
        second.findings[0].fingerprint
    )


def test_serialization(analyzer):
    result = scan(
        analyzer,
        """
for item in items:
    result = sorted(values)
""",
    )

    data = result.model_dump(mode="json")

    assert data["enabled_rules"] == len(analyzer.registry.get_enabled_rules())

    assert data["findings"][0]["rule_id"] == (
        "PERF-004"
    )

    assert data["findings"][0]["performance"][
        "dimension"
    ] == "redundancy"


def test_excluded_test_files(analyzer):
    result = analyzer.analyze(
        make_context({
            "tests/test_example.py": """
for a in items:
    for b in items:
        process(a, b)
""",
        })
    )

    assert result.findings == []

    assert result.statistics.excluded_files == 1
