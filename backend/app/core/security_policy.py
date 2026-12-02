SECURITY_REPORT_VERSION = "1.0.0"


# Source scanning limits

MAX_SECURITY_ANALYZED_FILES = 500

MAX_SECURITY_SOURCE_BYTES = 256 * 1024

MAX_SECURITY_TOTAL_BYTES = 5 * 1024 * 1024

MAX_SECURITY_LINE_LENGTH = 20_000


# Finding limits

MAX_SECURITY_FINDINGS = 5000

MAX_SECURITY_FINDINGS_PER_FILE = 100

MAX_SECURITY_FINDINGS_PER_RULE = 500

MAX_SECURITY_WARNINGS = 200


# Secret detection policy

MIN_SECRET_LENGTH = 8

MAX_SECRET_CANDIDATE_LENGTH = 4096

REDACTED_SECRET = "[REDACTED]"


# External scanner policy

BANDIT_TIMEOUT_SECONDS = 60

OSV_TIMEOUT_SECONDS = 15

MAX_OSV_PACKAGES = 500

MAX_OSV_BATCH_SIZE = 100


# Supported Python extensions

SECURITY_PYTHON_EXTENSIONS = frozenset({
    ".py",
    ".pyi"
})


# Supported text extensions for future secret scanning

SECURITY_TEXT_EXTENSIONS = frozenset({
    ".py",
    ".pyi",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".ini",
    ".cfg",
    ".conf",
    ".properties",
    ".xml",
    ".sh",
    ".ps1",
    ".txt",
    ".md"
})


# Security rule identifier prefixes

CUSTOM_SECURITY_RULE_PREFIX = "SEC"

BANDIT_RULE_PREFIX = "BANDIT"

DEPENDENCY_RULE_PREFIX = "DEP"

# Secret scanner limits

MAX_SECRET_FINDINGS_PER_FILE = 100

MAX_SECRET_FINDINGS = 2000

MAX_SECRET_SCAN_FILES = 500

MAX_SECRET_SCAN_BYTES = 5 * 1024 * 1024

MIN_GENERIC_SECRET_ENTROPY = 3.0

HIGH_SECRET_ENTROPY = 4.0


# Common non-production placeholder values

SECRET_PLACEHOLDERS = frozenset({
    "password",
    "your_password",
    "your_api_key",
    "your_token",
    "your_secret",
    "changeme",
    "change_me",
    "replace_me",
    "placeholder",
    "example",
    "dummy",
    "none",
    "null",
    "undefined",
    "redacted"
})