from app.schemas.finding import (
    FindingSeverity,
    FindingConfidence,
)


SECURITY_SCORING_VERSION = "1.0.0"

MAX_SECURITY_SCORE = 100.0

SECURITY_SEVERITY_WEIGHTS = {
    FindingSeverity.CRITICAL: 40.0,
    FindingSeverity.HIGH: 20.0,
    FindingSeverity.MEDIUM: 8.0,
    FindingSeverity.LOW: 2.0,
    FindingSeverity.INFO: 0.0,
}

SECURITY_CONFIDENCE_WEIGHTS = {
    FindingConfidence.HIGH: 1.0,
    FindingConfidence.MEDIUM: 0.75,
    FindingConfidence.LOW: 0.50,
}

UNKNOWN_DEPENDENCY_SEVERITY_WEIGHT = 8.0

SECURITY_GRADE_THRESHOLDS = (
    (90.0, "A"),
    (80.0, "B"),
    (70.0, "C"),
    (60.0, "D"),
    (0.0, "E"),
)

MAX_PRIORITY_SECURITY_FINDINGS = 10

MAX_SECURITY_ASSESSMENT_REASONS = 50

REQUIRED_SECURITY_SCANNERS = frozenset({
    "custom_ast",
    "secret_scanner",
    "bandit",
    "osv",
})

SEVERITY_PRIORITY = {
    FindingSeverity.CRITICAL: 0,
    FindingSeverity.HIGH: 1,
    FindingSeverity.MEDIUM: 2,
    FindingSeverity.LOW: 3,
    FindingSeverity.INFO: 4,
}

CONFIDENCE_PRIORITY = {
    FindingConfidence.HIGH: 0,
    FindingConfidence.MEDIUM: 1,
    FindingConfidence.LOW: 2,
}

SCANNER_PRIORITY = {
    "secret_scanner": 0,
    "custom_ast": 1,
    "bandit": 2,
    "osv": 3,
}