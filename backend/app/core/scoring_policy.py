from app.schemas.finding import FindingSeverity


SCORING_VERSION = "1.0.0"

MIN_SCORING_LINES = 1000

DUPLICATION_PENALTY_MULTIPLIER = 2.0


SEVERITY_WEIGHTS = {
    FindingSeverity.CRITICAL: 20.0,

    FindingSeverity.HIGH: 10.0,

    FindingSeverity.MEDIUM: 5.0,

    FindingSeverity.LOW: 2.0,

    FindingSeverity.INFO: 0.0
}


DIMENSION_WEIGHTS = {
    "complexity": 0.25,

    "maintainability": 0.25,

    "duplication": 0.20,

    "code_hygiene": 0.15,

    "error_handling": 0.15
}


RULE_DIMENSIONS = {
    "CQ-001": "complexity",

    "CQ-002": "complexity",

    "CQ-003": "maintainability",

    "CQ-004": "maintainability",

    "CQ-005": "maintainability",

    "CQ-006": "maintainability",

    "CQ-007": "duplication",

    "CQ-008": "code_hygiene",

    "CQ-009": "code_hygiene",

    "CQ-010": "maintainability",

    "CQ-011": "code_hygiene",

    "CQ-012": "maintainability",

    "CQ-013": "error_handling",

    "CQ-014": "error_handling",

    "CQ-015": "error_handling"
}


REQUIRED_SCORING_RULES = frozenset(
    RULE_DIMENSIONS
)


GRADE_THRESHOLDS = (
    (90, "A"),

    (80, "B"),

    (70, "C"),

    (60, "D"),

    (0, "E")
)