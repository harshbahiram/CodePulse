"""Heuristic scores for architecture and performance reports."""
from collections import Counter
from collections.abc import Callable, Iterable

from app.core.scoring_policy import GRADE_THRESHOLDS, SEVERITY_WEIGHTS
from app.core.security_scoring_policy import SECURITY_CONFIDENCE_WEIGHTS
from app.schemas.architecture import ArchitectureFinding
from app.schemas.finding import Finding
from app.schemas.performance import PerformanceDimension, PerformanceFinding
from app.schemas.quality_metrics import QualityScoreStatus
from app.schemas.static_assessment import DimensionAssessment, StaticAssessment


ARCHITECTURE_DIMENSIONS = {
    "ARCH-001": "layers", "ARCH-002": "coupling", "ARCH-003": "coupling",
    "ARCH-004": "cohesion", "ARCH-005": "module_complexity",
    "ARCH-006": "cycles", "ARCH-007": "cycles",
}


def _assessment(
    findings: Iterable[Finding], dimensions: Iterable[str], classify: Callable,
    analyzed_files: int, coverage_reasons: Iterable[str],
) -> StaticAssessment:
    reasons = sorted(set(coverage_reasons))
    if not analyzed_files:
        reasons.append("NO_ANALYZED_FILES")
    unique = {}
    for finding in findings:
        penalty = SEVERITY_WEIGHTS[finding.severity] * SECURITY_CONFIDENCE_WEIGHTS[finding.confidence]
        dimension = classify(finding)
        key = finding.fingerprint
        if key not in unique or penalty > unique[key][0]:
            unique[key] = (penalty, dimension)

    penalties = Counter()
    counts = Counter()
    for penalty, dimension in unique.values():
        penalties[dimension] += penalty
        counts[dimension] += 1

    def score_for(penalty):
        if not analyzed_files or (reasons and penalty == 0):
            return None
        return max(0.0, 100.0 - penalty)

    score = score_for(sum(penalties.values()))
    status = QualityScoreStatus.COMPLETE
    if not analyzed_files:
        status = QualityScoreStatus.UNAVAILABLE
    elif reasons:
        status = QualityScoreStatus.PROVISIONAL

    return StaticAssessment(
        status=status, score=score,
        grade=next((g for threshold, g in GRADE_THRESHOLDS
                    if score is not None and score >= threshold), None),
        analyzed_files=analyzed_files,
        dimensions={
            d: DimensionAssessment(unique_findings=counts[d], penalty=penalties[d],
                                   score=score_for(penalties[d]))
            for d in sorted(set(dimensions) | set(counts))
        },
        priority_fingerprints=sorted(unique, key=lambda k: (-unique[k][0], k))[:10],
        coverage_reasons=reasons,
    )


def score_architecture(findings: Iterable[ArchitectureFinding], analyzed_files: int,
                       coverage_reasons: Iterable[str] = ()) -> StaticAssessment:
    return _assessment(findings, ARCHITECTURE_DIMENSIONS.values(),
                       lambda f: ARCHITECTURE_DIMENSIONS.get(f.rule_id, "other"),
                       analyzed_files, coverage_reasons)


def score_performance(findings: Iterable[PerformanceFinding], analyzed_files: int,
                      coverage_reasons: Iterable[str] = ()) -> StaticAssessment:
    return _assessment(findings, [d.value for d in PerformanceDimension],
                       lambda f: f.performance.dimension.value, analyzed_files, coverage_reasons)
