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
)

from app.schemas.performance import (
    PerformanceFinding,
    PerformanceImpact,
)

from app.schemas.intelligence import AnalysisStatus

from test_code_quality_analyzer import make_context


@pytest.fixture
def analyzer():
    return PerformanceAnalyzer()


def scan(analyzer, source):
    return analyzer.analyze(
        make_context({
            "app/resources.py": source,
        })
    )


def test_registered_rules():
    registry = create_default_performance_registry()

    assert registry.total_rules == 23


@pytest.mark.parametrize(
    "source,expected_rule",
    [
        (
            'file = open("data.txt")',
            "PERF-012",
        ),
        (
            """
import sqlite3

conn = sqlite3.connect("database.db")
""",
            "PERF-013",
        ),
        (
            """
import requests

client = requests.Session()
""",
            "PERF-014",
        ),
        (
            "values = [0] * 1000000",
            "PERF-015",
        ),
        (
            "values = list(list(items))",
            "PERF-016",
        ),
        (
            """
with open("data.txt") as file:
    data = file.read()
""",
            "PERF-017",
        ),
    ],
)
def test_individual_resource_rules(
    analyzer,
    source,
    expected_rule,
):
    result = scan(analyzer, source)

    assert expected_rule in {
        finding.rule_id
        for finding in result.findings
    }

    assert result.status == AnalysisStatus.SUCCESS


def test_clean_source(analyzer):
    result = scan(
        analyzer,
        """
import requests
import sqlite3

with open("data.txt") as file:
    data = file.read(1024)

conn = sqlite3.connect("database.db")
conn.close()

with requests.Session() as client:
    process(client)

values = [0] * 100
items = list(values)
""",
    )

    assert result.status == AnalysisStatus.SUCCESS

    assert result.findings == []


def test_finding_category(analyzer):
    result = scan(
        analyzer,
        'file = open("data.txt")',
    )

    finding = result.findings[0]

    assert isinstance(
        finding,
        PerformanceFinding,
    )

    assert finding.category == (
        FindingCategory.PERFORMANCE
    )


def test_connection_severity(analyzer):
    result = scan(
        analyzer,
        """
import sqlite3

conn = sqlite3.connect("database.db")
""",
    )

    assert result.findings[0].severity == (
        FindingSeverity.HIGH
    )


def test_copy_severity(analyzer):
    result = scan(
        analyzer,
        "values = list(list(items))",
    )

    assert result.findings[0].severity == (
        FindingSeverity.LOW
    )


def test_memory_impact(analyzer):
    result = scan(
        analyzer,
        "values = [0] * 1000000",
    )

    assert PerformanceImpact.MEMORY in (
        result.findings[0].performance.impacts
    )


def test_allocation_evidence(analyzer):
    result = scan(
        analyzer,
        "values = [0] * 1000000",
    )

    evidence = result.findings[0].evidence

    assert any(
        item.metric_name == "collection_elements"
        and item.observed_value == 1000000
        for item in evidence
    )


def test_runtime_verification(analyzer):
    result = scan(
        analyzer,
        'file = open("data.txt")',
    )

    assert (
        result.findings[0]
        .performance
        .requires_runtime_verification
        is True
    )


def test_all_resource_rules(analyzer):
    result = scan(
        analyzer,
        """
import requests
import sqlite3

file = open("data.txt")
conn = sqlite3.connect("database.db")
client = requests.Session()

values = [0] * 1000000
copied = list(list(items))

with open("other.txt") as managed_file:
    content = managed_file.read()
""",
    )

    assert {
        finding.rule_id
        for finding in result.findings
    } == {
        "PERF-012",
        "PERF-013",
        "PERF-014",
        "PERF-015",
        "PERF-016",
        "PERF-017",
    }

    assert result.statistics.total_findings == 6

    assert result.status == AnalysisStatus.SUCCESS


def test_algorithmic_regression(analyzer):
    result = scan(
        analyzer,
        """
for a in items:
    for b in items:
        process(a, b)
""",
    )

    assert "PERF-001" in {
        finding.rule_id
        for finding in result.findings
    }


def test_database_regression(analyzer):
    result = scan(
        analyzer,
        """
for user in users:
    session.commit()
""",
    )

    assert "PERF-009" in {
        finding.rule_id
        for finding in result.findings
    }


def test_combined_performance_findings(analyzer):
    result = scan(
        analyzer,
        """
file = open("data.txt")

for a in items:
    for b in items:
        session.commit()
""",
    )

    assert {
        finding.rule_id
        for finding in result.findings
    } == {
        "PERF-001",
        "PERF-009",
        "PERF-012",
    }


def test_sensitive_arguments_not_exposed(analyzer):
    result = scan(
        analyzer,
        """
import psycopg

conn = psycopg.connect(
    "postgresql://user:secret-test-password@localhost/db"
)
""",
    )

    assert result.findings

    assert (
        "secret-test-password"
        not in result.model_dump_json()
    )


def test_deterministic_fingerprints(analyzer):
    source = 'file = open("data.txt")'

    first = scan(analyzer, source)
    second = scan(analyzer, source)

    assert first.findings[0].fingerprint == (
        second.findings[0].fingerprint
    )


def test_serialization(analyzer):
    result = scan(
        analyzer,
        'file = open("data.txt")',
    )

    data = result.model_dump(mode="json")

    assert data["enabled_rules"] == 23

    assert data["findings"][0]["rule_id"] == (
        "PERF-012"
    )


def test_excluded_test_files(analyzer):
    result = analyzer.analyze(
        make_context({
            "tests/test_resources.py": (
                'file = open("data.txt")'
            ),
        })
    )

    assert result.findings == []

    assert result.statistics.excluded_files == 1