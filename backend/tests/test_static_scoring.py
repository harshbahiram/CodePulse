import pytest

from app.metrics.static_scoring import score_architecture, score_performance
from app.schemas.architecture import ArchitectureFinding
from app.schemas.finding import FindingConfidence, FindingSeverity
from app.schemas.performance import PerformanceFinding


@pytest.mark.parametrize("score", [score_architecture, score_performance])
def test_coverage_and_grades(score):
    complete = score([], 1)
    assert complete.status.value == "complete"
    assert (complete.score, complete.grade.value) == (100, "A")
    partial = score([], 1, ["TREE_TRUNCATED"])
    assert partial.status.value == "provisional"
    assert partial.score is partial.grade is None
    assert all(d.score is None for d in partial.dimensions.values())
    assert score([], 0).status.value == "unavailable"


@pytest.mark.parametrize(("fn", "model", "rule", "category", "dimension"), [
    (score_architecture, ArchitectureFinding, "ARCH-005", "architecture", "module_complexity"),
    (score_performance, PerformanceFinding, "PERF-021", "performance", "asynchronous"),
])
def test_weighted_deduplication_and_priority(fn, model, rule, category, dimension):
    kwargs = {"performance": {"dimension": dimension}} if category == "performance" else {}
    finding = model(rule_id=rule, title="Review", description="Static finding",
                    category=category, finding_type="god_module" if category == "architecture"
                    else "blocking_async_operation", severity="high", confidence="medium",
                    location={"file_path": "app.py", "start_line": 1},
                    recommendation="Review this operation", **kwargs)
    weaker = finding.model_copy(update={"severity": FindingSeverity.LOW,
                                        "confidence": FindingConfidence.LOW})
    result = fn([weaker, finding], 1, ["PARTIAL"])
    assert result == fn([finding, weaker], 1, ["PARTIAL"])
    assert result.status.value == "provisional"
    assert result.score == 92.5
    assert result.priority_fingerprints == [finding.fingerprint]
    assert result.dimensions[dimension].penalty == 7.5
    rows = [model.model_validate({**finding.model_dump(), "location": {
        "file_path": "app.py", "start_line": i}}) for i in range(1, 21)]
    low = fn(rows, 1)
    assert (low.score, low.grade.value) == (0, "E")
    assert len(low.priority_fingerprints) == 10
