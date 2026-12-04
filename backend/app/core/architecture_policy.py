ARCHITECTURE_REPORT_VERSION = "1.0.0"

ARCHITECTURE_RULE_PREFIX = "ARCH"

# Resource limits
MAX_ARCHITECTURE_ANALYZED_FILES = 500
MAX_ARCHITECTURE_SOURCE_BYTES = 256 * 1024
MAX_ARCHITECTURE_TOTAL_BYTES = 5 * 1024 * 1024

MAX_ARCHITECTURE_FINDINGS = 3000
MAX_ARCHITECTURE_FINDINGS_PER_FILE = 100
MAX_ARCHITECTURE_WARNINGS = 200

MAX_ARCHITECTURE_GRAPH_NODES = 5000
MAX_ARCHITECTURE_GRAPH_EDGES = 20000

ARCHITECTURE_SUPPORTED_EXTENSIONS = frozenset({
    ".py",
    ".pyi",
})

# Coupling thresholds
HIGH_EFFERENT_COUPLING_THRESHOLD = 10
HIGH_AFFERENT_COUPLING_THRESHOLD = 15

# Module complexity thresholds
GOD_MODULE_LINE_THRESHOLD = 500
GOD_MODULE_FUNCTION_THRESHOLD = 25
GOD_MODULE_CLASS_THRESHOLD = 10

# Cohesion threshold
LOW_COHESION_THRESHOLD = 0.30

# Application layer discovery hints
LAYER_DIRECTORY_HINTS = {
    "presentation": frozenset({
        "api",
        "routes",
        "routers",
        "controllers",
        "views",
        "handlers",
        "endpoints",
    }),
    "application": frozenset({
        "services",
        "use_cases",
        "usecases",
        "application",
    }),
    "domain": frozenset({
        "domain",
        "entities",
        "business",
    }),
    "data_access": frozenset({
        "repositories",
        "repository",
        "dao",
        "database",
        "persistence",
    }),
    "infrastructure": frozenset({
        "infrastructure",
        "integrations",
        "clients",
        "adapters",
    }),
    "configuration": frozenset({
        "config",
        "configuration",
        "settings",
    }),
    "shared": frozenset({
        "utils",
        "utilities",
        "helpers",
        "common",
        "shared",
    }),
    "test": frozenset({
        "tests",
        "test",
        "testing",
    }),
}

# Candidate dependency policies.
# Enforcement requires reliable layer discovery.
RESTRICTED_LAYER_DEPENDENCIES = frozenset({
    ("domain", "presentation"),
    ("domain", "data_access"),
    ("domain", "infrastructure"),
    ("domain", "application"),
    ("data_access", "presentation"),
    ("data_access", "application"),
    ("application", "presentation"),
    ("infrastructure", "presentation"),
})