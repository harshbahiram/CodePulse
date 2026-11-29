MAX_INTELLIGENCE_FILES = 100

MAX_INTELLIGENCE_BYTES = 5 * 1024 * 1024

MAX_INTELLIGENCE_WARNINGS = 200

INTELLIGENCE_REPORT_VERSION = "1.0.0"

INTELLIGENCE_CONTENT_EXTENSIONS = frozenset({
    ".py",
    ".pyi",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".mjs",
    ".cjs"
})

INTELLIGENCE_CONFIG_FILES = frozenset({
    "dockerfile",
    "procfile",
    "setup.py",
    "setup.cfg",
    "manage.py",
    "vite.config.js",
    "vite.config.ts"
})