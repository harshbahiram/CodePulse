"""Deterministic ordering for scanner findings, available without an AI provider."""
from collections import Counter

from app.core.security_scoring_policy import SEVERITY_PRIORITY, CONFIDENCE_PRIORITY
from app.schemas.finding import FindingCategory


CATEGORY_PRIORITY = {FindingCategory.SECURITY: 0, FindingCategory.ARCHITECTURE: 1,
                     FindingCategory.PERFORMANCE: 2, FindingCategory.CODE_QUALITY: 3}
EFFORT_PRIORITY = {"small": 0, "medium": 1, "unknown": 2, "large": 3}


def prioritize(findings, *, edges=(), efforts=None):
    # Count each importing module once even if it imports the dependency repeatedly.
    incoming = Counter(target for _, target in {(e.source_path, e.target_path) for e in edges})
    efforts = efforts or {}

    def order(f):
        return (SEVERITY_PRIORITY[f.severity], CONFIDENCE_PRIORITY[f.confidence],
                CATEGORY_PRIORITY.get(f.category, 4), -incoming[f.location.file_path],
                -len(f.related_locations), -len(f.evidence),
                EFFORT_PRIORITY.get(efforts.get(f.fingerprint), 2),
                f.location.file_path, f.location.start_line, f.fingerprint)

    ordered = sorted(findings, key=order)
    unique = {}
    for f in ordered:
        unique.setdefault(f.fingerprint, f)
    return list(unique.values())
