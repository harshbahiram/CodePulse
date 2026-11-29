DIRECTORY_ROLES = {
    "src": "source",
    "app": "source",
    "lib": "source",

    "backend": "backend",
    "server": "backend",
    "api": "backend",

    "frontend": "frontend",
    "client": "frontend",
    "web": "frontend",

    "components": "components",
    "pages": "presentation",
    "views": "presentation",
    "templates": "presentation",

    "routes": "routing",
    "routers": "routing",
    "controllers": "controllers",
    "services": "services",
    "repositories": "data_access",

    "models": "models",
    "schemas": "schemas",
    "database": "database",
    "db": "database",
    "migrations": "database_migration",

    "tests": "testing",
    "test": "testing",
    "__tests__": "testing",

    "docs": "documentation",
    "documentation": "documentation",

    "config": "configuration",
    "configs": "configuration",
    "settings": "configuration",

    "utils": "utilities",
    "helpers": "utilities",
    "core": "core",

    "scripts": "scripts",
    "notebooks": "notebooks",
    "data": "data",
    "datasets": "data",

    "infra": "infrastructure",
    "infrastructure": "infrastructure",
    "terraform": "infrastructure",
    "k8s": "infrastructure",
    "kubernetes": "infrastructure",

    "public": "static_assets",
    "static": "static_assets",
    "assets": "static_assets",

    "apps": "applications",
    "packages": "packages",

    ".github": "automation"
}


PROJECT_MANIFESTS = frozenset({
    "requirements.txt",
    "pyproject.toml",
    "pipfile",
    "setup.py",
    "setup.cfg",
    "package.json",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "cargo.toml",
    "go.mod",
    "gemfile",
    "composer.json"
})


WORKSPACE_FILES = frozenset({
    "pnpm-workspace.yaml",
    "lerna.json",
    "nx.json",
    "turbo.json"
})


SOURCE_EXTENSIONS = frozenset({
    ".py",
    ".pyi",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".mjs",
    ".cjs",
    ".java",
    ".go",
    ".rs",
    ".c",
    ".cpp",
    ".cs",
    ".rb",
    ".php",
    ".kt",
    ".swift",
    ".vue",
    ".svelte"
})


CONFIGURATION_EXTENSIONS = frozenset({
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".ini",
    ".cfg",
    ".xml"
})


DOCUMENTATION_EXTENSIONS = frozenset({
    ".md",
    ".rst",
    ".txt"
})


TEST_DIRECTORY_NAMES = frozenset({
    "test",
    "tests",
    "__tests__",
    "testing"
})