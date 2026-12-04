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