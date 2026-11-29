LANGUAGE_EXTENSIONS = {
    ".py": "Python",
    ".pyi": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".java": "Java",
    ".c": "C",
    ".cpp": "C++",
    ".cc": "C++",
    ".cxx": "C++",
    ".cs": "C#",
    ".go": "Go",
    ".rs": "Rust",
    ".rb": "Ruby",
    ".php": "PHP",
    ".kt": "Kotlin",
    ".kts": "Kotlin",
    ".swift": "Swift",
    ".scala": "Scala",
    ".dart": "Dart",
    ".lua": "Lua",
    ".r": "R",
    ".sh": "Shell",
    ".bash": "Shell",
    ".ps1": "PowerShell",
    ".bat": "Batch",
    ".sql": "SQL",
    ".html": "HTML",
    ".htm": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".sass": "Sass",
    ".vue": "Vue",
    ".svelte": "Svelte",
    ".tf": "HCL",
    ".hcl": "HCL"
}


TECHNOLOGY_FILES = {
    "requirements.txt": ("pip", "package_manager"),
    "pipfile": ("Pipenv", "package_manager"),
    "pipfile.lock": ("Pipenv", "package_manager"),
    "poetry.lock": ("Poetry", "package_manager"),
    "uv.lock": ("uv", "package_manager"),

    "package-lock.json": ("npm", "package_manager"),
    "yarn.lock": ("Yarn", "package_manager"),
    "pnpm-lock.yaml": ("pnpm", "package_manager"),
    "bun.lock": ("Bun", "package_manager"),
    "bun.lockb": ("Bun", "package_manager"),

    "pom.xml": ("Maven", "build_tool"),
    "build.gradle": ("Gradle", "build_tool"),
    "build.gradle.kts": ("Gradle", "build_tool"),
    "makefile": ("Make", "build_tool"),

    "cargo.toml": ("Cargo", "package_manager"),
    "go.mod": ("Go Modules", "package_manager"),
    "gemfile": ("Bundler", "package_manager"),
    "composer.json": ("Composer", "package_manager"),

    "dockerfile": ("Docker", "containerization"),
    "docker-compose.yml": ("Docker Compose", "containerization"),
    "docker-compose.yaml": ("Docker Compose", "containerization"),
    "compose.yml": ("Docker Compose", "containerization"),
    "compose.yaml": ("Docker Compose", "containerization"),

    "jenkinsfile": ("Jenkins", "ci_cd"),
    ".gitlab-ci.yml": ("GitLab CI", "ci_cd"),
    "azure-pipelines.yml": ("Azure Pipelines", "ci_cd"),

    "vite.config.js": ("Vite", "build_tool"),
    "vite.config.ts": ("Vite", "build_tool"),
    "webpack.config.js": ("Webpack", "build_tool"),

    "pytest.ini": ("Pytest", "testing"),
    "tox.ini": ("Tox", "testing"),

    "alembic.ini": ("Alembic", "database_migration")
}


TECHNOLOGY_EXTENSIONS = {
    ".tf": ("Terraform", "infrastructure"),
    ".tfvars": ("Terraform", "infrastructure")
}