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
    PerformanceDimension,
    PerformanceImpact,
    PerformanceFinding,
)

from app.schemas.intelligence import AnalysisStatus

from test_code_quality_analyzer import make_context


@pytest.fixture
def analyzer():
    return PerformanceAnalyzer()


def scan(analyzer, source):
    return analyzer.analyze(
        make_context({
            "app/repositories/users.py": source,
        })
    )


def test_registered_rules():
    registry = create_default_performance_registry()

    registered = {rule.metadata.rule_id for rule in registry.get_all_rules()}
    assert {"PERF-007", "PERF-008", "PERF-009", "PERF-010", "PERF-011"} <= registered


@pytest.mark.parametrize(
    "source,expected_rule",
    [
        (
            """
for user in users:
    session.query(Order).first()
""",
            "PERF-007",
        ),
        (
            """
for user in users:
    cursor.execute(
        "UPDATE users SET active = TRUE"
    )
""",
            "PERF-008",
        ),
        (
            """
for user in users:
    session.commit()
""",
            "PERF-009",
        ),
        (
            """
users = session.query(User).all()
""",
            "PERF-010",
        ),
        (
            """
for user in users:
    session.add(user)
""",
            "PERF-011",
        ),
    ],
)
def test_individual_database_rules(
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


def test_clean_database_source(analyzer):
    result = scan(
        analyzer,
        """
session.add_all(users)
session.commit()

results = session.query(User).limit(100).all()
""",
    )

    assert result.status == AnalysisStatus.SUCCESS

    assert result.findings == []


def test_database_finding_category(analyzer):
    result = scan(
        analyzer,
        """
for user in users:
    session.commit()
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


def test_database_dimension(analyzer):
    result = scan(
        analyzer,
        """
for user in users:
    session.commit()
""",
    )

    assert result.findings[0].performance.dimension == (
        PerformanceDimension.DATABASE
    )


def test_commit_severity(analyzer):
    result = scan(
        analyzer,
        """
for user in users:
    session.commit()
""",
    )

    assert result.findings[0].severity == (
        FindingSeverity.HIGH
    )


def test_memory_impact(analyzer):
    result = scan(
        analyzer,
        """
users = session.query(User).all()
""",
    )

    assert PerformanceImpact.MEMORY in (
        result.findings[0].performance.impacts
    )


def test_runtime_verification(analyzer):
    result = scan(
        analyzer,
        """
for user in users:
    session.commit()
""",
    )

    assert (
        result.findings[0]
        .performance
        .requires_runtime_verification
        is True
    )


def test_all_database_rules(analyzer):
    result = scan(
        analyzer,
        """
for user in users:
    session.query(Order).first()

    cursor.execute(
        "UPDATE users SET active = TRUE"
    )

    session.add(user)

    session.commit()

users = session.query(User).all()
""",
    )

    assert {
        finding.rule_id
        for finding in result.findings
    } == {
        "PERF-007",
        "PERF-008",
        "PERF-009",
        "PERF-010",
        "PERF-011",
    }

    assert result.statistics.total_findings == 5


def test_dimension_statistics(analyzer):
    result = scan(
        analyzer,
        """
for user in users:
    session.add(user)
    session.commit()
""",
    )

    assert result.statistics.dimension_counts == {
        "database": 2,
    }


def test_combined_performance_rules(analyzer):
    result = scan(
        analyzer,
        """
for user in users:
    for order in orders:
        session.commit()
""",
    )

    rule_ids = {
        finding.rule_id
        for finding in result.findings
    }

    assert "PERF-001" in rule_ids

    assert "PERF-009" in rule_ids


def test_sql_content_not_exposed(analyzer):
    result = scan(
        analyzer,
        """
for user in users:
    cursor.execute(
        "SELECT * FROM users WHERE token = 'sensitive-test-value'"
    )
""",
    )

    assert result.findings

    serialized = result.model_dump_json()

    assert "sensitive-test-value" not in serialized


def test_deterministic_fingerprints(analyzer):
    source = """
for user in users:
    session.commit()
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
for user in users:
    session.commit()
""",
    )

    data = result.model_dump(mode="json")

    assert data["enabled_rules"] == len(analyzer.registry.get_enabled_rules())

    assert data["findings"][0]["rule_id"] == (
        "PERF-009"
    )

    assert data["findings"][0]["performance"][
        "dimension"
    ] == "database"


def test_excluded_test_files(analyzer):
    result = analyzer.analyze(
        make_context({
            "tests/test_database.py": """
for user in users:
    session.commit()
""",
        })
    )

    assert result.findings == []

    assert result.statistics.excluded_files == 1
