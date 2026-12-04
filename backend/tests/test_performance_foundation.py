import pytest

from pydantic import ValidationError

from app.schemas.performance import (
    PerformanceImpact,
    ComplexityEstimate,
    PerformanceMetadata,
    PerformanceFinding,
    FilePerformanceMetrics,
    PerformanceAnalysisStatistics,
    PerformanceAnalysisResult,
)

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingLocation,
)

from app.schemas.intelligence import AnalysisStatus

from app.rules.base import RuleMetadata

from app.rules.performance.base import BasePerformanceRule

from app.rules.performance.default_registry import (
    create_default_performance_registry,
)

from app.core.performance_policy import (
    MAX_PERFORMANCE_ANALYZED_FILES,
    MAX_PERFORMANCE_AST_NODES,
    NESTED_LOOP_WARNING_DEPTH,
    NESTED_LOOP_HIGH_DEPTH,
    BLOCKING_ASYNC_FUNCTIONS,
    RESOURCE_CREATION_FUNCTIONS,
)


class SamplePerformanceRule(BasePerformanceRule):

    @property
    def metadata(self):
        return RuleMetadata(
            rule_id="PERF-999",
            name="Synthetic performance rule",
            description="Synthetic performance finding",
            category=FindingCategory.PERFORMANCE,
            finding_type=FindingType.INEFFICIENT_LOOP,
            default_severity=FindingSeverity.MEDIUM,
        )

    def analyze(self, context):
        return [
            self.create_performance_finding(
                location=FindingLocation(
                    file_path="main.py",
                    start_line=5,
                ),
                description="Synthetic nested loop issue",
                recommendation="Review repeated lookups",
                performance=PerformanceMetadata(
                    impact=PerformanceImpact.CPU,
                    estimated_complexity=(
                        ComplexityEstimate.QUADRATIC
                    ),
                    suggested_complexity=(
                        ComplexityEstimate.LINEAR
                    ),
                ),
            )
        ]


def test_performance_category():
    assert FindingCategory.PERFORMANCE.value == "performance"


def test_performance_impact():
    assert PerformanceImpact.CPU.value == "cpu"
    assert PerformanceImpact.DATABASE.value == "database"


def test_complexity_estimate():
    assert ComplexityEstimate.LINEAR.value == "O(n)"
    assert ComplexityEstimate.QUADRATIC.value == "O(n^2)"


def test_default_performance_metadata():
    metadata = PerformanceMetadata()

    assert metadata.impact == PerformanceImpact.UNKNOWN

    assert metadata.estimated_complexity == (
        ComplexityEstimate.UNKNOWN
    )


def test_performance_finding_creation():
    finding = SamplePerformanceRule().analyze(None)[0]

    assert isinstance(finding, PerformanceFinding)
    assert finding.rule_id == "PERF-999"
    assert finding.category == FindingCategory.PERFORMANCE
    assert finding.performance.impact == PerformanceImpact.CPU


def test_performance_finding_serialization():
    finding = SamplePerformanceRule().analyze(None)[0]

    data = finding.model_dump(mode="json")

    assert data["performance"]["estimated_complexity"] == (
        "O(n^2)"
    )


def test_performance_fingerprint_deterministic():
    first = SamplePerformanceRule().analyze(None)[0]
    second = SamplePerformanceRule().analyze(None)[0]

    assert first.fingerprint == second.fingerprint


def test_valid_file_metrics():
    metrics = FilePerformanceMetrics(
        file_path="main.py",
        total_loops=5,
        nested_loops=2,
        maximum_loop_depth=3,
        database_query_candidates=4,
        database_queries_in_loops=2,
    )

    assert metrics.total_loops == 5
    assert metrics.maximum_loop_depth == 3


@pytest.mark.parametrize(
    "values",
    [
        {"total_loops": -1},
        {"total_loops": 1, "nested_loops": 2},
        {"total_loops": 1, "maximum_loop_depth": 3},
        {"total_loops": 1, "maximum_loop_depth": 0},
        {
            "database_query_candidates": 1,
            "database_queries_in_loops": 2,
        },
        {
            "resource_creation_candidates": 1,
            "unmanaged_resource_candidates": 2,
        },
    ],
)
def test_invalid_file_metrics(values):
    with pytest.raises(ValidationError):
        FilePerformanceMetrics(
            file_path="main.py",
            **values,
        )


def test_invalid_file_statistics():
    with pytest.raises(ValidationError):
        PerformanceAnalysisStatistics(
            total_candidate_files=5,
            analyzed_files=2,
        )


def test_invalid_severity_statistics():
    with pytest.raises(ValidationError):
        PerformanceAnalysisStatistics(
            total_findings=1,
        )


def test_invalid_affected_files():
    with pytest.raises(ValidationError):
        PerformanceAnalysisStatistics(
            total_candidate_files=1,
            analyzed_files=1,
            affected_files=2,
        )


def test_empty_performance_result():
    result = PerformanceAnalysisResult(
        analyzer_name="performance_analyzer",
        status=AnalysisStatus.SKIPPED,
    )

    assert result.findings == []
    assert result.statistics.total_findings == 0


def test_result_count_validation():
    finding = SamplePerformanceRule().analyze(None)[0]

    with pytest.raises(ValidationError):
        PerformanceAnalysisResult(
            analyzer_name="performance_analyzer",
            status=AnalysisStatus.SUCCESS,
            findings=[finding],
        )


def test_performance_registry_empty():
    registry = create_default_performance_registry()

    assert registry.total_rules == 0


def test_performance_registry_independent():
    first = create_default_performance_registry()
    second = create_default_performance_registry()

    first.register(SamplePerformanceRule())

    assert first.total_rules == 1
    assert second.total_rules == 0


def test_performance_resource_limits():
    assert MAX_PERFORMANCE_ANALYZED_FILES > 0
    assert MAX_PERFORMANCE_AST_NODES > 0


def test_loop_thresholds():
    assert NESTED_LOOP_WARNING_DEPTH >= 2

    assert NESTED_LOOP_HIGH_DEPTH > (
        NESTED_LOOP_WARNING_DEPTH
    )


def test_blocking_function_policy():
    assert "time.sleep" in BLOCKING_ASYNC_FUNCTIONS
    assert "requests.get" in BLOCKING_ASYNC_FUNCTIONS


def test_resource_creation_policy():
    assert "builtins.open" in RESOURCE_CREATION_FUNCTIONS
    assert "socket.socket" in RESOURCE_CREATION_FUNCTIONS