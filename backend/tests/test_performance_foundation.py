import pytest

from pydantic import ValidationError

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence,
    FindingLocation,
)

from app.schemas.performance import (
    PerformanceDimension,
    PerformanceImpact,
    ComplexityEstimate,
    PerformanceMetadata,
    PerformanceFinding,
    PerformanceSeverityStatistics,
    PerformanceAnalysisStatistics,
)

from app.rules.performance.default_registry import (
    create_default_performance_registry,
)


def make_finding(**overrides):
    data = {
        "rule_id": "PERF-001",
        "rule_version": "1.0.0",
        "title": "Potential inefficient algorithm",
        "description": "Nested iteration detected",
        "category": FindingCategory.PERFORMANCE,
        "finding_type": FindingType.INEFFICIENT_ALGORITHM,
        "severity": FindingSeverity.MEDIUM,
        "confidence": FindingConfidence.MEDIUM,
        "location": FindingLocation(
            file_path="app/example.py",
            start_line=5,
        ),
        "recommendation": "Review the nested iteration",
        "performance": PerformanceMetadata(
            dimension=PerformanceDimension.ALGORITHMIC,
            impacts=[PerformanceImpact.CPU],
            loop_depth=2,
        ),
    }

    data.update(overrides)

    return PerformanceFinding(**data)


def test_performance_dimensions():
    assert len(PerformanceDimension) == 6


def test_complexity_estimates():
    assert ComplexityEstimate.QUADRATIC.value == "O(n^2)"
    assert ComplexityEstimate.UNKNOWN.value == "unknown"


def test_default_metadata():
    metadata = PerformanceMetadata(
        dimension=PerformanceDimension.MEMORY
    )

    assert metadata.impacts == []

    assert metadata.estimated_time_complexity == (
        ComplexityEstimate.UNKNOWN
    )

    assert metadata.requires_runtime_verification is True


def test_metadata_with_complexity():
    metadata = PerformanceMetadata(
        dimension=PerformanceDimension.ALGORITHMIC,
        estimated_time_complexity=(
            ComplexityEstimate.QUADRATIC
        ),
        loop_depth=2,
    )

    assert metadata.loop_depth == 2


def test_duplicate_impacts():
    with pytest.raises(ValidationError):
        PerformanceMetadata(
            dimension=PerformanceDimension.MEMORY,
            impacts=[
                PerformanceImpact.MEMORY,
                PerformanceImpact.MEMORY,
            ],
        )


def test_negative_loop_depth():
    with pytest.raises(ValidationError):
        PerformanceMetadata(
            dimension=PerformanceDimension.ALGORITHMIC,
            loop_depth=-1,
        )


def test_performance_finding():
    finding = make_finding()

    assert finding.category == FindingCategory.PERFORMANCE
    assert finding.rule_id == "PERF-001"
    assert finding.fingerprint


def test_invalid_finding_category():
    with pytest.raises(ValidationError):
        make_finding(
            category=FindingCategory.SECURITY
        )


def test_finding_serialization():
    data = make_finding().model_dump(mode="json")

    assert data["category"] == "performance"

    assert data["performance"]["dimension"] == (
        "algorithmic"
    )


def test_fingerprint_deterministic():
    first = make_finding()
    second = make_finding()

    assert first.fingerprint == second.fingerprint


def test_severity_statistics():
    statistics = PerformanceSeverityStatistics(
        high=2,
        medium=3,
        low=1,
    )

    assert statistics.total == 6


def test_empty_statistics():
    statistics = PerformanceAnalysisStatistics()

    assert statistics.total_candidate_files == 0
    assert statistics.total_findings == 0


def test_valid_file_statistics():
    statistics = PerformanceAnalysisStatistics(
        total_candidate_files=10,
        analyzed_files=5,
        excluded_files=2,
        skipped_files=2,
        failed_files=1,
    )

    assert statistics.analyzed_files == 5


def test_invalid_file_statistics():
    with pytest.raises(ValidationError):
        PerformanceAnalysisStatistics(
            total_candidate_files=10,
            analyzed_files=5,
        )


def test_invalid_affected_files():
    with pytest.raises(ValidationError):
        PerformanceAnalysisStatistics(
            total_candidate_files=1,
            analyzed_files=1,
            affected_files=2,
        )


def test_invalid_severity_statistics():
    with pytest.raises(ValidationError):
        PerformanceAnalysisStatistics(
            total_findings=5,
        )


def test_invalid_dimension_counts():
    with pytest.raises(ValidationError):
        PerformanceAnalysisStatistics(
            dimension_counts={
                "unknown_dimension": 0,
            }
        )


def test_negative_rule_count():
    with pytest.raises(ValidationError):
        PerformanceAnalysisStatistics(
            rule_counts={
                "PERF-001": -1,
            }
        )


def test_default_registry_empty():
    registry = create_default_performance_registry()

    assert registry.total_rules == 0


def test_registry_instances_independent():
    first = create_default_performance_registry()
    second = create_default_performance_registry()

    assert first is not second