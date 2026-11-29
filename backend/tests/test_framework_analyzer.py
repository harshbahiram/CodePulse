from unittest.mock import Mock

import pytest

from app.analyzers.framework_analyzer import (
    FrameworkAnalyzer
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus
)

from app.schemas.framework import (
    ConfidenceLevel
)

from app.schemas.repository_tree import (
    RepositoryTreeEntry
)

from app.schemas.repository_file import (
    RepositoryFileContent
)


@pytest.fixture
def analyzer():

    return FrameworkAnalyzer()


def make_context(
    files,
    truncated=False
):

    context = Mock(spec=RepositoryContext)

    context.tree = Mock()

    context.tree.entries = []

    context.tree.truncated = truncated

    context.file_contents = {}

    for path, content in files.items():

        size = (
            len(content.encode("utf-8"))
            if content is not None
            else 100
        )

        entry = RepositoryTreeEntry(
            path=path,
            mode="100644",
            type="blob",
            sha="a" * 40,
            size=size
        )

        context.tree.entries.append(entry)

        if content is not None:

            context.file_contents[path] = (
                RepositoryFileContent(
                    path=path,
                    sha="a" * 40,
                    commit_sha="b" * 40,
                    size=size,
                    content=content
                )
            )

    return context


@pytest.mark.parametrize(
    "dependency,expected",
    [
        ("fastapi==0.115.0", "FastAPI"),
        ("Django>=5.0", "Django"),
        ("Flask", "Flask"),
        ("torch>=2.0", "PyTorch"),
        ("tensorflow", "TensorFlow"),
        ("scikit_learn>=1.0", "Scikit-learn"),
        ("streamlit", "Streamlit"),
        ("fastapi[standard]", "FastAPI")
    ]
)
def test_python_dependency_detection(
    analyzer,
    dependency,
    expected
):

    context = make_context({
        "requirements.txt": dependency
    })

    result = analyzer.analyze(context)

    assert result.total_frameworks == 1

    assert result.frameworks[0].name == expected

    assert result.frameworks[0].confidence_score == 60


@pytest.mark.parametrize(
    "package,expected",
    [
        ("react", "React"),
        ("vue", "Vue"),
        ("next", "Next.js"),
        ("express", "Express"),
        ("@angular/core", "Angular"),
        ("@nestjs/core", "NestJS")
    ]
)
def test_javascript_dependency_detection(
    analyzer,
    package,
    expected
):

    import json

    context = make_context({
        "package.json": json.dumps({
            "dependencies": {
                package: "^1.0.0"
            }
        })
    })

    result = analyzer.analyze(context)

    assert result.frameworks[0].name == expected


def test_python_import_detection(analyzer):

    context = make_context({
        "main.py": "from fastapi import FastAPI"
    })

    result = analyzer.analyze(context)

    assert result.frameworks[0].name == "FastAPI"

    assert result.frameworks[0].confidence_score == 40

    assert result.frameworks[0].confidence == (
        ConfidenceLevel.LOW
    )


def test_import_alias_detection(analyzer):

    context = make_context({
        "train.py": "from sklearn.model_selection import train_test_split"
    })

    result = analyzer.analyze(context)

    assert result.frameworks[0].name == "Scikit-learn"


def test_high_confidence(analyzer):

    context = make_context({
        "requirements.txt": "fastapi",
        "main.py": "from fastapi import FastAPI"
    })

    result = analyzer.analyze(context)

    assert result.frameworks[0].confidence_score == 100

    assert result.frameworks[0].confidence == (
        ConfidenceLevel.HIGH
    )


def test_repeated_imports_do_not_inflate_score(analyzer):

    context = make_context({
        "main.py": "import fastapi",
        "routes.py": "import fastapi",
        "service.py": "import fastapi"
    })

    result = analyzer.analyze(context)

    assert result.frameworks[0].confidence_score == 40

    assert len(result.frameworks[0].evidence) == 3


def test_configuration_detection(analyzer):

    context = make_context({
        "next.config.js": None
    })

    result = analyzer.analyze(context)

    assert result.frameworks[0].name == "Next.js"

    assert result.frameworks[0].confidence_score == 30


def test_pyproject_detection(analyzer):

    context = make_context({
        "pyproject.toml": (
            '[project]\n'
            'dependencies = ["fastapi>=0.100"]'
        )
    })

    result = analyzer.analyze(context)

    assert result.frameworks[0].name == "FastAPI"


def test_poetry_detection(analyzer):

    context = make_context({
        "pyproject.toml": (
            '[tool.poetry.dependencies]\n'
            'django = "^5.0"'
        )
    })

    result = analyzer.analyze(context)

    assert result.frameworks[0].name == "Django"


def test_pipfile_detection(analyzer):

    context = make_context({
        "Pipfile": (
            '[packages]\n'
            'flask = "*"'
        )
    })

    result = analyzer.analyze(context)

    assert result.frameworks[0].name == "Flask"


def test_spring_boot_detection(analyzer):

    context = make_context({
        "pom.xml": """
        <project>
            <parent>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-starter-parent</artifactId>
            </parent>
        </project>
        """
    })

    result = analyzer.analyze(context)

    assert result.frameworks[0].name == "Spring Boot"


def test_invalid_python_content(analyzer):

    context = make_context({
        "main.py": "def invalid("
    })

    result = analyzer.analyze(context)

    assert result.status == AnalysisStatus.PARTIAL

    assert result.warnings[0].code == (
        "FRAMEWORK_PARSE_ERROR"
    )


def test_invalid_json_content(analyzer):

    context = make_context({
        "package.json": "{ invalid json"
    })

    result = analyzer.analyze(context)

    assert result.status == AnalysisStatus.PARTIAL


def test_missing_content(analyzer):

    context = make_context({
        "main.py": None
    })

    result = analyzer.analyze(context)

    assert result.missing_content_files == 1

    assert result.status == AnalysisStatus.PARTIAL


def test_ignored_directory(analyzer):

    context = make_context({
        ".venv/lib/main.py": "import django",
        "src/main.py": "import fastapi"
    })

    result = analyzer.analyze(context)

    assert result.total_frameworks == 1

    assert result.frameworks[0].name == "FastAPI"


def test_no_false_positive_from_comments(analyzer):

    context = make_context({
        "main.py": "# import django\nprint('Hello')"
    })

    result = analyzer.analyze(context)

    assert result.total_frameworks == 0


def test_relative_import_not_detected(analyzer):

    context = make_context({
        "main.py": "from .fastapi import example"
    })

    result = analyzer.analyze(context)

    assert result.total_frameworks == 0


def test_truncated_tree(analyzer):

    context = make_context(
        {"main.py": "import flask"},
        truncated=True
    )

    result = analyzer.analyze(context)

    assert result.status == AnalysisStatus.PARTIAL

    assert result.tree_truncated is True


def test_empty_repository(analyzer):

    result = analyzer.analyze(make_context({}))

    assert result.total_frameworks == 0

    assert result.status == AnalysisStatus.SUCCESS


def test_multiple_frameworks(analyzer):

    context = make_context({
        "requirements.txt": "fastapi\nstreamlit",
        "package.json": '{"dependencies": {"react": "^19"}}'
    })

    result = analyzer.analyze(context)

    assert result.total_frameworks == 3

    assert {
        item.name
        for item in result.frameworks
    } == {"FastAPI", "Streamlit", "React"}


def test_deterministic_results(analyzer):

    files = {
        "main.py": "import fastapi",
        "requirements.txt": "fastapi\nflask"
    }

    first = analyzer.analyze(
        make_context(files)
    )

    second = analyzer.analyze(
        make_context(dict(reversed(list(files.items()))))
    )

    assert first.model_dump() == second.model_dump()