MAX_FILE_SIZE = 256 * 1024

MAX_TOTAL_FILE_SIZE = 10 * 1024 * 1024

MAX_SELECTED_FILES = 500


IGNORED_DIRECTORIES = frozenset({
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    "coverage",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".next",
    "vendor",
    "target"
})


SUPPORTED_EXTENSIONS = frozenset({
    ".py", ".pyi",
    ".js", ".jsx", ".mjs", ".cjs",
    ".ts", ".tsx",
    ".java",
    ".c", ".cpp", ".h", ".hpp",
    ".html", ".css", ".scss",
    ".json", ".yaml", ".yml",
    ".toml", ".ini", ".cfg",
    ".sql",
    ".sh", ".ps1", ".bat",
    ".md", ".rst", ".txt",
    ".tf", ".hcl",
    ".xml", ".lock"
})


SUPPORTED_FILENAMES = frozenset({
    "dockerfile",
    "makefile",
    "jenkinsfile",
    "procfile",
    ".gitignore",
    ".dockerignore",
    ".env.example",
    "pipfile",
    "gemfile",
    "license"
})


SENSITIVE_EXTENSIONS = frozenset({
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".jks",
    ".keystore"
})


SENSITIVE_FILENAMES = frozenset({
    "credentials.json",
    "secrets.json",
    "secrets.yaml",
    "secrets.yml",
    "id_rsa",
    "id_ed25519",
    "id_dsa",
    ".npmrc",
    ".pypirc",
    ".netrc"
})

PRIORITY_FILENAMES = frozenset({
    "requirements.txt",
    "requirements-dev.txt",
    "pyproject.toml",
    "setup.py",
    "setup.cfg",
    "pipfile",
    "pipfile.lock",
    "poetry.lock",
    "uv.lock",
    "package.json",
    "pom.xml",
    "build.gradle"
})


PYTHON_EXTENSIONS = frozenset({
    ".py", ".pyi"
})


SOURCE_EXTENSIONS = frozenset({
    ".js", ".jsx", ".mjs", ".cjs",
    ".ts", ".tsx",
    ".java",
    ".c", ".cpp", ".h", ".hpp",
    ".sql"
})


CONFIG_EXTENSIONS = frozenset({
    ".json", ".yaml", ".yml",
    ".toml", ".ini", ".cfg",
    ".xml", ".tf", ".hcl",
    ".sh", ".ps1", ".bat"
})


DOCUMENTATION_EXTENSIONS = frozenset({
    ".md", ".rst", ".txt"
})


TEST_DIRECTORIES = frozenset({
    "test",
    "tests",
    "__tests__",
    "testing"
})