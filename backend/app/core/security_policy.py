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

# SQL analysis policy

MAX_ASSIGNMENT_RESOLUTION_DEPTH = 10

MAX_SQL_EXPRESSION_NODES = 2000

SQL_EXECUTION_METHODS = frozenset({
    "execute",
    "executemany",
    "executescript",
    "exec_driver_sql"
})

SQL_RECEIVER_NAMES = frozenset({
    "cursor",
    "cur",
    "connection",
    "conn",
    "db",
    "database",
    "session",
    "engine"
})

SQL_STATEMENT_KEYWORDS = frozenset({
    "SELECT",
    "INSERT",
    "UPDATE",
    "DELETE",
    "CREATE",
    "ALTER",
    "DROP",
    "TRUNCATE",
    "REPLACE",
    "WITH",
    "MERGE"
})

# Command injection analysis policy

OS_COMMAND_FUNCTIONS = frozenset({
    "os.system",
    "os.popen"
})

SUBPROCESS_COMMAND_FUNCTIONS = frozenset({
    "subprocess.run",
    "subprocess.call",
    "subprocess.check_call",
    "subprocess.check_output",
    "subprocess.Popen",
    "subprocess.getoutput",
    "subprocess.getstatusoutput"
})

IMPLICIT_SHELL_FUNCTIONS = frozenset({
    "os.system",
    "os.popen",
    "subprocess.getoutput",
    "subprocess.getstatusoutput"
})

# Cryptography analysis policy

WEAK_HASH_ALGORITHMS = frozenset({
    "md5",
    "sha1"
})

INSECURE_RANDOM_FUNCTIONS = frozenset({
    "random.random",
    "random.randint",
    "random.randrange",
    "random.choice",
    "random.choices",
    "random.getrandbits",
    "random.uniform",
    "random.randbytes",
    "random.sample"
})

SECURITY_RANDOM_CONTEXT_WORDS = frozenset({
    "password",
    "passwd",
    "token",
    "secret",
    "otp",
    "nonce",
    "salt",
    "key",
    "credential",
    "session",
    "csrf",
    "verification"
})

WEAK_CIPHER_FUNCTIONS = frozenset({
    "Crypto.Cipher.DES.new",
    "Crypto.Cipher.DES3.new",
    "Crypto.Cipher.ARC4.new",
    "Crypto.Cipher.ARC2.new",

    "Cryptodome.Cipher.DES.new",
    "Cryptodome.Cipher.DES3.new",
    "Cryptodome.Cipher.ARC4.new",
    "Cryptodome.Cipher.ARC2.new",

    "cryptography.hazmat.primitives.ciphers.algorithms.DES",
    "cryptography.hazmat.primitives.ciphers.algorithms.TripleDES",
    "cryptography.hazmat.primitives.ciphers.algorithms.ARC4",
    "cryptography.hazmat.primitives.ciphers.algorithms.Blowfish",

    "cryptography.hazmat.decrepit.ciphers.algorithms.TripleDES",
    "cryptography.hazmat.decrepit.ciphers.algorithms.ARC4",
    "cryptography.hazmat.decrepit.ciphers.algorithms.Blowfish"
})

ECB_MODE_CONSTRUCTORS = frozenset({
    "cryptography.hazmat.primitives.ciphers.modes.ECB"
})

PYCRYPTODOME_AES_FUNCTIONS = frozenset({
    "Crypto.Cipher.AES.new",
    "Cryptodome.Cipher.AES.new"
})

# Configuration and deserialization analysis policy

UNSAFE_PICKLE_FUNCTIONS = frozenset({
    "pickle.load",
    "pickle.loads",
    "pickle.Unpickler",
    "_pickle.load",
    "_pickle.loads",
    "_pickle.Unpickler",
    "dill.load",
    "dill.loads",
    "cloudpickle.load",
    "cloudpickle.loads"
})

UNSAFE_YAML_FUNCTIONS = frozenset({
    "yaml.unsafe_load",
    "yaml.unsafe_load_all"
})

CONFIGURABLE_YAML_FUNCTIONS = frozenset({
    "yaml.load",
    "yaml.load_all"
})

UNSAFE_YAML_LOADERS = frozenset({
    "yaml.Loader",
    "yaml.UnsafeLoader",
    "yaml.CLoader",
    "yaml.CUnsafeLoader"
})

HTTP_VERIFICATION_FUNCTIONS = frozenset({
    "requests.get",
    "requests.post",
    "requests.put",
    "requests.patch",
    "requests.delete",
    "requests.head",
    "requests.options",
    "requests.request",

    "httpx.get",
    "httpx.post",
    "httpx.put",
    "httpx.patch",
    "httpx.delete",
    "httpx.head",
    "httpx.options",
    "httpx.request",
    "httpx.Client",
    "httpx.AsyncClient"
})

UNVERIFIED_SSL_FUNCTIONS = frozenset({
    "ssl._create_unverified_context"
})

DEBUG_CONFIGURATION_FUNCTIONS = frozenset({
    "flask.Flask.run",
    "fastapi.FastAPI",
    "starlette.applications.Starlette",
    "django.conf.settings.configure"
})

XML_PARSER_FUNCTIONS = frozenset({
    "lxml.etree.XMLParser",
    "lxml.etree.ETCompatXMLParser"
})

INSECURE_TEMP_FILE_FUNCTIONS = frozenset({
    "tempfile.mktemp"
})

# Bandit integration policy

MAX_BANDIT_FILES = 100

MAX_BANDIT_FILE_BYTES = 256 * 1024

MAX_BANDIT_TOTAL_BYTES = 5 * 1024 * 1024

MAX_BANDIT_OUTPUT_BYTES = 10 * 1024 * 1024

MAX_BANDIT_FINDINGS = 2000

MAX_BANDIT_FINDINGS_PER_FILE = 100

MAX_BANDIT_WARNINGS = 100

BANDIT_SUPPORTED_EXTENSIONS = frozenset({
    ".py",
    ".pyi"
})

# OSV dependency vulnerability scanning policy

OSV_API_BASE_URL = "https://api.osv.dev/v1"

OSV_SUPPORTED_ECOSYSTEMS = frozenset({
    "PyPI",
    "npm",
    "Maven"
})

MAX_OSV_RESPONSE_BYTES = 5 * 1024 * 1024

MAX_OSV_ADVISORIES = 500

MAX_OSV_FINDINGS = 2000

MAX_OSV_WARNINGS = 100

MAX_OSV_PAGES_PER_BATCH = 10

MAX_OSV_SCAN_SECONDS = 120

MAX_OSV_PACKAGE_NAME_LENGTH = 250

MAX_OSV_VERSION_LENGTH = 100