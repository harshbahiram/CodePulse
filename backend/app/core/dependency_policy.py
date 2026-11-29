MANIFEST_FILES = {
    "pyproject.toml": "pyproject",
    "pipfile": "pipfile",
    "package.json": "npm",
    "pom.xml": "maven"
}


NPM_DEPENDENCY_SECTIONS = {
    "dependencies": "runtime",
    "devDependencies": "development",
    "optionalDependencies": "optional",
    "peerDependencies": "peer"
}


MAVEN_SCOPE_MAPPING = {
    "compile": "runtime",
    "runtime": "runtime",
    "test": "development",
    "provided": "provided",
    "system": "provided",
    "import": "build"
}


DEVELOPMENT_GROUPS = frozenset({
    "dev",
    "development",
    "test",
    "tests",
    "testing",
    "lint",
    "docs"
})


def detect_manifest_type(filename: str) -> str | None:

    filename = filename.lower()

    if filename in MANIFEST_FILES:

        return MANIFEST_FILES[filename]

    if (
        filename.startswith("requirements")
        and filename.endswith(".txt")
    ):

        return "requirements"

    return None