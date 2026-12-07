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

# Layer discovery scoring
LAYER_DIRECTORY_WEIGHT = 4
LAYER_FILENAME_WEIGHT = 3
LAYER_IMPORT_WEIGHT = 1
LAYER_CLASS_WEIGHT = 3
LAYER_DECORATOR_WEIGHT = 4

LAYER_MINIMUM_SCORE = 3
LAYER_HIGH_CONFIDENCE_SCORE = 7
LAYER_MINIMUM_SCORE_MARGIN = 2

MAX_LAYER_EVIDENCE = 20

LAYER_FILENAME_SUFFIXES = {
    "presentation": (
        "_controller",
        "_router",
        "_route",
        "_view",
        "_endpoint",
    ),
    "application": (
        "_service",
        "_use_case",
        "_usecase",
    ),
    "domain": (
        "_entity",
        "_value_object",
    ),
    "data_access": (
        "_repository",
        "_dao",
    ),
    "infrastructure": (
        "_client",
        "_adapter",
        "_gateway",
    ),
    "configuration": (
        "_config",
        "_settings",
    ),
    "shared": (
        "_utils",
        "_helper",
    ),
}

LAYER_FILENAME_HINTS = {
    "presentation": frozenset({
        "routes", "router", "views", "controllers",
    }),
    "configuration": frozenset({
        "config", "settings", "configuration",
    }),
    "shared": frozenset({
        "utils", "helpers",
    }),
}

LAYER_IMPORT_HINTS = {
    "presentation": frozenset({
        "fastapi",
        "flask",
        "django.http",
        "django.views",
        "rest_framework.views",
        "rest_framework.viewsets",
        "starlette.responses",
    }),
    "data_access": frozenset({
        "sqlalchemy",
        "django.db",
        "psycopg",
        "psycopg2",
        "sqlite3",
        "pymongo",
    }),
    "infrastructure": frozenset({
        "requests",
        "httpx",
        "boto3",
        "redis",
        "aiohttp",
    }),
    "configuration": frozenset({
        "pydantic_settings",
        "dotenv",
    }),
    "test": frozenset({
        "pytest",
        "unittest",
    }),
}

LAYER_CLASS_SUFFIXES = {
    "presentation": (
        "Controller",
        "APIView",
        "ViewSet",
        "Router",
    ),
    "application": (
        "Service",
        "UseCase",
    ),
    "domain": (
        "Entity",
        "ValueObject",
    ),
    "data_access": (
        "Repository",
        "DAO",
    ),
    "infrastructure": (
        "Client",
        "Adapter",
        "Gateway",
    ),
    "configuration": (
        "Settings",
        "Config",
    ),
    "test": (
        "TestCase",
    ),
}

HTTP_ROUTE_DECORATORS = frozenset({
    "get",
    "post",
    "put",
    "patch",
    "delete",
    "head",
    "options",
    "route",
    "websocket",
    "api_route",
})

ROUTE_RECEIVER_HINTS = frozenset({
    "app",
    "router",
    "api",
    "blueprint",
    "bp",
})

# Architectural dependency analysis
LAYER_VIOLATION_RULE_ID = "ARCH-001"

MAX_LAYER_DEPENDENCY_EDGES = 20000
MAX_LAYER_VIOLATION_FINDINGS = 3000

# Explicit activation prevents imposing one architecture
# style on every repository.
DEFAULT_LAYER_POLICY_ENABLED = False

LAYER_CONFIDENCE_RANKS = {
    "low": 1,
    "medium": 2,
    "high": 3,
}

MIN_LAYER_VIOLATION_CONFIDENCE = "medium"

EXCLUDED_DEPENDENCY_LAYERS = frozenset({
    "unknown",
    "test",
})

# Module coupling and cohesion policies

HIGH_AFFERENT_COUPLING_THRESHOLD = 15
HIGH_EFFERENT_COUPLING_THRESHOLD = 10

MIN_COHESION_FUNCTIONS = 4
MAX_COHESION_FUNCTIONS = 100
LOW_MODULE_COHESION_THRESHOLD = 0.20

GOD_MODULE_MIN_LINES = 500
GOD_MODULE_MIN_FUNCTIONS = 20
GOD_MODULE_MIN_CLASSES = 8
GOD_MODULE_MIN_SIGNALS = 3

MAX_MODULE_METRIC_FINDINGS = 3000

MODULE_METRIC_RULE_IDS = frozenset({
    "ARCH-002",
    "ARCH-003",
    "ARCH-004",
    "ARCH-005",
})

MODULE_METRIC_EXCLUDED_DIRECTORIES = frozenset({
    "tests",
    "test",
    "migrations",
    "alembic",
    "generated",
    "vendor",
    "third_party",
})

# Circular dependency analysis

DIRECT_CIRCULAR_DEPENDENCY_RULE_ID = "ARCH-006"
MULTI_MODULE_CIRCULAR_DEPENDENCY_RULE_ID = "ARCH-007"

MAX_CIRCULAR_DEPENDENCY_MODULES = 5000
MAX_CIRCULAR_DEPENDENCY_EDGES = 20000
MAX_CIRCULAR_DEPENDENCY_FINDINGS = 1000

MAX_CYCLE_EVIDENCE_EDGES = 50
MAX_CYCLE_RELATED_LOCATIONS = 20

MIN_CIRCULAR_COMPONENT_SIZE = 2

CIRCULAR_DEPENDENCY_RULE_IDS = frozenset({
    "ARCH-006",
    "ARCH-007",
})