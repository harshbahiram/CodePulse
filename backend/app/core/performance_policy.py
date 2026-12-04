PERFORMANCE_REPORT_VERSION = "1.0.0"

PERFORMANCE_RULE_PREFIX = "PERF"

# Resource limits
MAX_PERFORMANCE_ANALYZED_FILES = 500
MAX_PERFORMANCE_SOURCE_BYTES = 256 * 1024
MAX_PERFORMANCE_TOTAL_BYTES = 5 * 1024 * 1024

MAX_PERFORMANCE_FINDINGS = 3000
MAX_PERFORMANCE_FINDINGS_PER_FILE = 100
MAX_PERFORMANCE_WARNINGS = 200

MAX_PERFORMANCE_AST_NODES = 50000
MAX_PERFORMANCE_EXPRESSION_NODES = 2000

PERFORMANCE_SUPPORTED_EXTENSIONS = frozenset({
    ".py",
    ".pyi",
})

# Performance heuristics
NESTED_LOOP_WARNING_DEPTH = 2
NESTED_LOOP_HIGH_DEPTH = 3

REPEATED_COMPUTATION_THRESHOLD = 3

LARGE_COLLECTION_LITERAL_THRESHOLD = 1000

# Potential database operations
DATABASE_QUERY_METHODS = frozenset({
    "execute",
    "executemany",
    "fetchone",
    "fetchall",
    "fetchmany",
    "query",
    "scalar",
    "scalars",
    "get",
    "filter",
    "all",
})

# Potentially blocking synchronous operations
BLOCKING_ASYNC_FUNCTIONS = frozenset({
    "time.sleep",
    "requests.get",
    "requests.post",
    "requests.put",
    "requests.patch",
    "requests.delete",
    "requests.request",
    "urllib.request.urlopen",
    "subprocess.run",
    "subprocess.call",
    "subprocess.check_call",
    "subprocess.check_output",
    "os.system",
    "builtins.open",
})

# Resource creation candidates
RESOURCE_CREATION_FUNCTIONS = frozenset({
    "builtins.open",
    "socket.socket",
    "sqlite3.connect",
    "psycopg.connect",
    "psycopg2.connect",
    "requests.Session",
    "httpx.Client",
    "httpx.AsyncClient",
})

RESOURCE_RELEASE_METHODS = frozenset({
    "close",
    "aclose",
    "release",
    "dispose",
})

# Operations requiring contextual investigation
POTENTIALLY_EXPENSIVE_BUILTINS = frozenset({
    "builtins.sorted",
    "builtins.sum",
    "builtins.min",
    "builtins.max",
    "builtins.list",
    "builtins.set",
})

PERFORMANCE_REPORT_VERSION = "1.0.0"
PERFORMANCE_RULE_VERSION = "1.0.0"

# Resource limits
MAX_PERFORMANCE_ANALYZED_FILES = 500
MAX_PERFORMANCE_SOURCE_BYTES = 256 * 1024
MAX_PERFORMANCE_TOTAL_BYTES = 5 * 1024 * 1024

MAX_PERFORMANCE_FINDINGS = 5000
MAX_PERFORMANCE_WARNINGS = 200

MAX_PERFORMANCE_FINDINGS_PER_FILE = 100
MAX_PERFORMANCE_FINDINGS_PER_RULE = 500

# Supported source files
PERFORMANCE_SUPPORTED_EXTENSIONS = frozenset({
    ".py",
    ".pyi",
})

# Rule identifier
PERFORMANCE_RULE_PREFIX = "PERF-"

# Algorithmic analysis thresholds
MIN_NESTED_LOOP_DEPTH = 2
HIGH_NESTED_LOOP_DEPTH = 3

MAX_LOOP_ANALYSIS_DEPTH = 20

# Database analysis thresholds
MIN_DATABASE_OPERATIONS_IN_LOOP = 1

# Resource analysis thresholds
MAX_RESOURCE_TRACKING_DEPTH = 20

# Excluded directories
PERFORMANCE_EXCLUDED_DIRECTORIES = frozenset({
    "tests",
    "test",
    "migrations",
    "alembic",
    "generated",
    "vendor",
    "third_party",
    "__pycache__",
    ".venv",
    "venv",
})

# Algorithmic performance rules

NESTED_LOOP_RULE_ID = "PERF-001"
EXCESSIVE_LOOP_NESTING_RULE_ID = "PERF-002"
LINEAR_MEMBERSHIP_RULE_ID = "PERF-003"
REPEATED_SORTING_RULE_ID = "PERF-004"
REPEATED_COLLECTION_OPERATION_RULE_ID = "PERF-005"
STRING_CONCATENATION_RULE_ID = "PERF-006"

ALGORITHMIC_RULE_IDS = frozenset({
    NESTED_LOOP_RULE_ID,
    EXCESSIVE_LOOP_NESTING_RULE_ID,
    LINEAR_MEMBERSHIP_RULE_ID,
    REPEATED_SORTING_RULE_ID,
    REPEATED_COLLECTION_OPERATION_RULE_ID,
    STRING_CONCATENATION_RULE_ID,
})

MAX_CONSTANT_LOOP_ITERATIONS = 10

EXPENSIVE_COLLECTION_OPERATIONS = frozenset({
    "sum",
    "min",
    "max",
    "list",
    "tuple",
    "set",
})

MAX_ALGORITHMIC_PATTERNS_PER_FILE = 1000

# Database performance rules
N_PLUS_ONE_QUERY_RULE_ID = "PERF-007"
DATABASE_WRITE_LOOP_RULE_ID = "PERF-008"
REPEATED_COMMIT_RULE_ID = "PERF-009"
UNBOUNDED_RETRIEVAL_RULE_ID = "PERF-010"
INDIVIDUAL_INSERT_RULE_ID = "PERF-011"

DATABASE_IMPORT_HINTS = frozenset({
    "django.db", "sqlalchemy", "sqlite3", "psycopg", "psycopg2",
})
DATABASE_RECEIVER_HINTS = frozenset({
    "session", "db", "cursor", "connection", "conn", "objects",
})

# Query builders such as filter() are lazy. Count the calls that fetch rows.
DATABASE_READ_METHODS = frozenset({
    "all", "first", "get", "one", "one_or_none", "count", "exists",
    "scalar", "fetchone", "fetchmany", "fetchall",
})
DATABASE_WRITE_METHODS = frozenset({"update", "delete", "save"})
DATABASE_INSERT_METHODS = frozenset({"add", "create", "insert"})
DATABASE_BULK_METHODS = frozenset({
    "add_all", "bulk_create", "bulk_update", "executemany",
})
DATABASE_BOUNDING_METHODS = frozenset({"limit"})
DATABASE_SQL_READ_KEYWORDS = frozenset({"SELECT"})
DATABASE_SQL_WRITE_KEYWORDS = frozenset({"UPDATE", "DELETE", "REPLACE"})

MAX_DATABASE_PATTERNS_PER_FILE = 1000

# Resource and memory performance rules

UNCLOSED_FILE_RULE_ID = "PERF-012"
UNCLOSED_CONNECTION_RULE_ID = "PERF-013"
UNMANAGED_HTTP_CLIENT_RULE_ID = "PERF-014"
EXCESSIVE_ALLOCATION_RULE_ID = "PERF-015"
REDUNDANT_COPY_RULE_ID = "PERF-016"
FULL_FILE_READ_RULE_ID = "PERF-017"

RESOURCE_PERFORMANCE_RULE_IDS = frozenset({
    UNCLOSED_FILE_RULE_ID,
    UNCLOSED_CONNECTION_RULE_ID,
    UNMANAGED_HTTP_CLIENT_RULE_ID,
    EXCESSIVE_ALLOCATION_RULE_ID,
    REDUNDANT_COPY_RULE_ID,
    FULL_FILE_READ_RULE_ID,
})

LARGE_ALLOCATION_THRESHOLD = 100_000

MAX_RESOURCE_PATTERNS_PER_FILE = 1000

FILE_RESOURCE_FACTORIES = frozenset({
    "open",
    "builtins.open",
    "io.open",
})

DATABASE_RESOURCE_FACTORIES = frozenset({
    "sqlite3.connect",
    "psycopg.connect",
    "psycopg2.connect",
    "asyncpg.connect",
    "aiosqlite.connect",
    "pymysql.connect",
    "mysql.connector.connect",
})

HTTP_RESOURCE_FACTORIES = frozenset({
    "requests.Session",
    "requests.sessions.Session",
    "httpx.Client",
    "httpx.AsyncClient",
    "aiohttp.ClientSession",
})

ASYNC_RESOURCE_CLEANUP = {
    "httpx.AsyncClient": "aclose",
    "aiohttp.ClientSession": "close",
    "asyncpg.connect": "close",
    "aiosqlite.connect": "close",
}

COLLECTION_COPY_CONSTRUCTORS = frozenset({
    "list",
    "tuple",
    "set",
    "dict",
})