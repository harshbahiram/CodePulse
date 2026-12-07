import pytest

from app.analyzers.performance.performance_analyzer import (
    PerformanceAnalyzer,
)

from app.rules.performance.base import (
    BasePerformanceRule,
)

from app.rules.registry import RuleRegistry

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingLocation,
)

from app.schemas.intelligence import AnalysisStatus

from app.schemas.performance import (
    PerformanceDimension,
    PerformanceImpact,
    PerformanceFinding,
)

from test_code_quality_analyzer import make_context

# Use the same RuleMetadata import path as the
# existing code-quality and security rules.
from app.rules.base import RuleMetadata


class SyntheticPerformanceRule(BasePerformanceRule):

    @property
    def metadata(self):
        return RuleMetadata(
            rule_id="PERF-999",
            name="Synthetic performance rule",
            description="Used for infrastructure testing",
            category=FindingCategory.PERFORMANCE,
            finding_type=FindingType.INEFFICIENT_ALGORITHM,
            default_severity=FindingSeverity.MEDIUM,
        )

    @property
    def dimension(self):
        return PerformanceDimension.ALGORITHMIC

    def analyze(self, context):
        return [
            self.create_performance_finding(
                location=FindingLocation(
                    file_path=context.parsed_file.path,
                    start_line=1,
                ),
                description="Synthetic performance finding",
                recommendation="Review the synthetic finding",
                impacts=[PerformanceImpact.CPU],
            )
        ]


class FailingPerformanceRule(SyntheticPerformanceRule):

    def analyze(self, context):
        raise RuntimeError("Synthetic rule failure")


@pytest.fixture
def analyzer():
    registry = RuleRegistry()

    registry.register(
        SyntheticPerformanceRule()
    )

    return PerformanceAnalyzer(
        registry=registry
    )


def test_analyzer_name(analyzer):
    assert analyzer.name == "performance_analyzer"


def test_default_registry():
    analyzer = PerformanceAnalyzer()

    assert analyzer.registry.total_rules == 23


def test_empty_registry_skips_analysis():
    analyzer = PerformanceAnalyzer(
        registry=RuleRegistry()
    )

    result = analyzer.analyze(
        make_context({
            "app/example.py": "pass",
        })
    )

    assert result.status == AnalysisStatus.SKIPPED
    assert result.enabled_rules == 0
    assert result.statistics.analyzed_files == 0
    assert result.statistics.skipped_files == 1

    assert any(
        warning.code == "NO_PERFORMANCE_RULES"
        for warning in result.warnings
    )

def test_empty_repository(analyzer):
    result = analyzer.analyze(
        make_context({})
    )

    assert result.status == AnalysisStatus.SKIPPED
    assert result.findings == []


def test_synthetic_rule_execution(analyzer):
    result = analyzer.analyze(
        make_context({
            "app/example.py": "pass",
        })
    )

    assert result.status == AnalysisStatus.SUCCESS
    assert result.statistics.analyzed_files == 1
    assert result.statistics.total_findings == 1

    assert isinstance(
        result.findings[0],
        PerformanceFinding,
    )

    assert result.findings[0].rule_id == "PERF-999"


def test_multiple_files(analyzer):
    result = analyzer.analyze(
        make_context({
            "app/a.py": "pass",
            "app/b.py": "pass",
        })
    )

    assert result.statistics.analyzed_files == 2
    assert result.statistics.total_findings == 2
    assert result.statistics.affected_files == 2


def test_dimension_statistics(analyzer):
    result = analyzer.analyze(
        make_context({
            "app/example.py": "pass",
        })
    )

    assert result.statistics.dimension_counts == {
        "algorithmic": 1,
    }


def test_rule_statistics(analyzer):
    result = analyzer.analyze(
        make_context({
            "app/example.py": "pass",
        })
    )

    assert result.statistics.rule_counts == {
        "PERF-999": 1,
    }


def test_severity_statistics(analyzer):
    result = analyzer.analyze(
        make_context({
            "app/example.py": "pass",
        })
    )

    assert result.statistics.severity_counts.medium == 1


@pytest.mark.parametrize(
    "path",
    [
        "tests/example.py",
        "app/test_example.py",
        "app/example_test.py",
        "app/migrations/example.py",
        "app/generated/example.py",
        "app/conftest.py",
        "app/example.js",
    ],
)
def test_exclusion_policy(analyzer, path):
    assert analyzer.is_excluded(path) is True


def test_regular_source_file(analyzer):
    assert analyzer.is_excluded(
        "app/services/users.py"
    ) is False


def test_excluded_file_statistics(analyzer):
    result = analyzer.analyze(
        make_context({
            "app/example.py": "pass",
            "tests/test_example.py": "pass",
        })
    )

    assert result.statistics.analyzed_files == 1
    assert result.statistics.excluded_files == 1
    assert result.statistics.total_findings == 1


def test_invalid_python_source(analyzer):
    result = analyzer.analyze(
        make_context({
            "app/valid.py": "pass",
            "app/invalid.py": "def broken(",
        })
    )

    assert result.status == AnalysisStatus.PARTIAL
    assert result.statistics.failed_files == 1


def test_file_limit(analyzer, monkeypatch):
    monkeypatch.setattr(
        "app.analyzers.performance."
        "performance_analyzer."
        "MAX_PERFORMANCE_ANALYZED_FILES",
        1,
    )

    result = analyzer.analyze(
        make_context({
            "app/a.py": "pass",
            "app/b.py": "pass",
        })
    )

    assert result.analysis_limit_reached is True
    assert result.statistics.analyzed_files == 1
    assert result.statistics.skipped_files == 1
    assert result.status == AnalysisStatus.PARTIAL


def test_source_byte_limit(analyzer, monkeypatch):
    monkeypatch.setattr(
        "app.analyzers.performance."
        "performance_analyzer."
        "MAX_PERFORMANCE_SOURCE_BYTES",
        1,
    )

    result = analyzer.analyze(
        make_context({
            "app/example.py": "pass",
        })
    )

    assert result.analysis_limit_reached is True
    assert result.statistics.skipped_files == 1
    assert result.findings == []


def test_finding_limit(analyzer, monkeypatch):
    monkeypatch.setattr(
        "app.analyzers.performance."
        "performance_analyzer."
        "MAX_PERFORMANCE_FINDINGS",
        0,
    )

    result = analyzer.analyze(
        make_context({
            "app/example.py": "pass",
        })
    )

    assert result.findings_truncated is True
    assert result.findings == []
    assert result.statistics.total_findings == 0
    assert result.status == AnalysisStatus.PARTIAL


def test_rule_failure():
    registry = RuleRegistry()

    registry.register(
        FailingPerformanceRule()
    )

    analyzer = PerformanceAnalyzer(
        registry=registry
    )

    result = analyzer.analyze(
        make_context({
            "app/example.py": "pass",
        })
    )

    assert result.status in {
        AnalysisStatus.PARTIAL,
        AnalysisStatus.FAILED,
    }

    assert result.findings == []


def test_serialization(analyzer):
    result = analyzer.analyze(
        make_context({
            "app/example.py": "pass",
        })
    )

    data = result.model_dump(mode="json")

    assert data["enabled_rules"] == 1

    assert data["findings"][0]["performance"][
        "dimension"
    ] == "algorithmic"


def test_deterministic_findings(analyzer):
    context = make_context({
        "app/b.py": "pass",
        "app/a.py": "pass",
    })

    first = analyzer.analyze(context)
    second = analyzer.analyze(context)

    assert [
        finding.fingerprint
        for finding in first.findings
    ] == [
        finding.fingerprint
        for finding in second.findings
    ]


def test_reuse_parsed_ast(analyzer):
    context = make_context({
        "app/example.py": "pass",
    })

    ast_report, parsed_files = (
        analyzer.ast_analyzer.analyze_with_trees(
            context
        )
    )

    result = analyzer.analyze_parsed(
        ast_report,
        parsed_files,
    )

    assert result.statistics.analyzed_files == 1
    assert result.statistics.total_findings == 1
