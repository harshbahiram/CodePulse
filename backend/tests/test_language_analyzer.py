from unittest.mock import Mock

import pytest

from app.analyzers.language_analyzer import (
    LanguageAnalyzer
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus
)

from app.schemas.repository import (
    RepositoryLanguages
)

from app.schemas.repository_tree import (
    RepositoryTreeEntry
)


@pytest.fixture
def analyzer():

    return LanguageAnalyzer()


def make_entry(
    path,
    size=100,
    mode="100644",
    entry_type="blob"
):

    return RepositoryTreeEntry(
        path=path,
        mode=mode,
        type=entry_type,
        sha="a" * 40,
        size=size
    )


def make_context(
    entries,
    truncated=False,
    languages=None
):

    context = Mock(spec=RepositoryContext)

    context.tree = Mock()

    context.tree.entries = entries

    context.tree.truncated = truncated

    context.languages = languages

    return context


@pytest.mark.parametrize(
    "path,expected_language",
    [
        ("main.py", "Python"),
        ("app.js", "JavaScript"),
        ("index.ts", "TypeScript"),
        ("App.jsx", "JavaScript"),
        ("App.tsx", "TypeScript"),
        ("Main.java", "Java"),
        ("main.go", "Go"),
        ("main.rs", "Rust"),
        ("index.html", "HTML"),
        ("styles.css", "CSS"),
        ("MAIN.PY", "Python")
    ]
)
def test_language_detection(
    analyzer,
    path,
    expected_language
):

    context = make_context([
        make_entry(path)
    ])

    result = analyzer.analyze(context)

    assert result.primary_language == expected_language

    assert result.total_language_files == 1


def test_language_distribution(analyzer):

    context = make_context([
        make_entry("main.py", 600),
        make_entry("app.js", 300),
        make_entry("styles.css", 100)
    ])

    result = analyzer.analyze(context)

    percentages = {
        item.language: item.percentage
        for item in result.languages
    }

    assert percentages["Python"] == 60.0

    assert percentages["JavaScript"] == 30.0

    assert percentages["CSS"] == 10.0

    assert result.total_language_bytes == 1000


def test_primary_language(analyzer):

    context = make_context([
        make_entry("first.py", 100),
        make_entry("second.py", 100),
        make_entry("app.js", 500)
    ])

    result = analyzer.analyze(context)

    assert result.primary_language == "JavaScript"


def test_language_file_count(analyzer):

    context = make_context([
        make_entry("main.py"),
        make_entry("auth.py"),
        make_entry("database.py")
    ])

    result = analyzer.analyze(context)

    assert result.languages[0].file_count == 3


def test_ignored_directories(analyzer):

    context = make_context([
        make_entry("src/main.py"),
        make_entry(".venv/lib/example.py"),
        make_entry("node_modules/index.js"),
        make_entry("build/output.js")
    ])

    result = analyzer.analyze(context)

    assert result.total_analyzed_files == 1

    assert result.ignored_files == 3

    assert result.primary_language == "Python"


def test_unclassified_files(analyzer):

    context = make_context([
        make_entry("README.md"),
        make_entry("config.json"),
        make_entry("image.png")
    ])

    result = analyzer.analyze(context)

    assert result.primary_language is None

    assert result.total_language_files == 0

    assert result.unclassified_files == 3


def test_empty_repository(analyzer):

    context = make_context([])

    result = analyzer.analyze(context)

    assert result.total_analyzed_files == 0

    assert result.languages == []

    assert result.primary_language is None

    assert result.status == AnalysisStatus.SUCCESS


def test_zero_byte_files(analyzer):

    context = make_context([
        make_entry("main.py", 0)
    ])

    result = analyzer.analyze(context)

    assert result.languages[0].percentage == 0.0

    assert result.total_language_bytes == 0


def test_non_regular_files(analyzer):

    context = make_context([
        make_entry(
            "src",
            size=None,
            mode="040000",
            entry_type="tree"
        ),
        make_entry(
            "link.py",
            mode="120000"
        ),
        make_entry(
            "external",
            size=None,
            mode="160000",
            entry_type="commit"
        ),
        make_entry("main.py")
    ])

    result = analyzer.analyze(context)

    assert result.total_analyzed_files == 1


@pytest.mark.parametrize(
    "path,expected_technology",
    [
        ("requirements.txt", "pip"),
        ("poetry.lock", "Poetry"),
        ("package-lock.json", "npm"),
        ("Dockerfile", "Docker"),
        ("Dockerfile.dev", "Docker"),
        ("docker-compose.yml", "Docker Compose"),
        (".github/workflows/test.yml", "GitHub Actions"),
        ("infra/main.tf", "Terraform"),
        ("alembic.ini", "Alembic"),
        ("vite.config.js", "Vite")
    ]
)
def test_technology_detection(
    analyzer,
    path,
    expected_technology
):

    context = make_context([
        make_entry(path)
    ])

    result = analyzer.analyze(context)

    technologies = {
        item.name
        for item in result.technologies
    }

    assert expected_technology in technologies


def test_technology_evidence(analyzer):

    context = make_context([
        make_entry("backend/Dockerfile"),
        make_entry("frontend/Dockerfile")
    ])

    result = analyzer.analyze(context)

    docker = next(
        item
        for item in result.technologies
        if item.name == "Docker"
    )

    assert docker.evidence == [
        "backend/Dockerfile",
        "frontend/Dockerfile"
    ]


def test_truncated_tree(analyzer):

    context = make_context(
        [make_entry("main.py")],
        truncated=True
    )

    result = analyzer.analyze(context)

    assert result.status == AnalysisStatus.PARTIAL

    assert result.tree_truncated is True

    assert any(
        warning.code == "TREE_TRUNCATED"
        for warning in result.warnings
    )


def test_github_language_statistics(analyzer):

    languages = RepositoryLanguages(
        languages={
            "Python": 1000,
            "HTML": 500
        },
        total_bytes=1500
    )

    context = make_context(
        [make_entry("main.py")],
        languages=languages
    )

    result = analyzer.analyze(context)

    assert result.github_languages == {
        "Python": 1000,
        "HTML": 500
    }


def test_deterministic_results(analyzer):

    entries = [
        make_entry("main.py"),
        make_entry("app.js"),
        make_entry("Dockerfile")
    ]

    first = analyzer.analyze(
        make_context(entries)
    )

    second = analyzer.analyze(
        make_context(list(reversed(entries)))
    )

    assert first.model_dump() == second.model_dump()