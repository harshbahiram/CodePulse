from unittest.mock import Mock

import pytest

from app.analyzers.entry_point_analyzer import (
    EntryPointAnalyzer
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus
)

from app.schemas.entry_point import (
    EntryPointType,
    EntryPointConfidence
)

from app.schemas.repository_tree import (
    RepositoryTreeEntry
)

from app.schemas.repository_file import (
    RepositoryFileContent
)


@pytest.fixture
def analyzer():

    return EntryPointAnalyzer()


def make_context(files, truncated=False):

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

        context.tree.entries.append(
            RepositoryTreeEntry(
                path=path,
                mode="100644",
                type="blob",
                sha="a" * 40,
                size=size
            )
        )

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
    "content",
    [
        "from fastapi import FastAPI\napp = FastAPI()",
        "import fastapi\napp = fastapi.FastAPI()",
        "from fastapi import FastAPI as API\napp = API()"
    ]
)
def test_fastapi_detection(analyzer, content):

    result = analyzer.analyze(
        make_context({
            "app/main.py": content
        })
    )

    entry = result.entry_points[0]

    assert entry.entry_type == EntryPointType.FASTAPI

    assert entry.symbol == "app"

    assert entry.confidence == (
        EntryPointConfidence.HIGH
    )

    assert entry.content_verified is True

    assert entry.line_number == 2


def test_flask_detection(analyzer):

    result = analyzer.analyze(
        make_context({
            "app.py": (
                "from flask import Flask\n"
                "app = Flask(__name__)"
            )
        })
    )

    assert result.entry_points[0].entry_type == (
        EntryPointType.FLASK
    )


def test_django_wsgi(analyzer):

    result = analyzer.analyze(
        make_context({
            "project/wsgi.py": (
                "from django.core.wsgi import "
                "get_wsgi_application\n"
                "application = get_wsgi_application()"
            )
        })
    )

    assert result.entry_points[0].entry_type == (
        EntryPointType.DJANGO_WSGI
    )


def test_django_asgi(analyzer):

    result = analyzer.analyze(
        make_context({
            "project/asgi.py": (
                "from django.core.asgi import "
                "get_asgi_application\n"
                "application = get_asgi_application()"
            )
        })
    )

    assert result.entry_points[0].entry_type == (
        EntryPointType.DJANGO_ASGI
    )


def test_django_management(analyzer):

    result = analyzer.analyze(
        make_context({
            "manage.py": (
                "from django.core.management import "
                "execute_from_command_line\n"
                "execute_from_command_line([])"
            )
        })
    )

    assert result.entry_points[0].entry_type == (
        EntryPointType.DJANGO_MANAGEMENT
    )


@pytest.mark.parametrize(
    "condition",
    [
        '__name__ == "__main__"',
        '"__main__" == __name__'
    ]
)
def test_python_main_guard(
    analyzer,
    condition
):

    result = analyzer.analyze(
        make_context({
            "run.py": (
                f"if {condition}:\n"
                "    main()"
            )
        })
    )

    assert result.entry_points[0].entry_type == (
        EntryPointType.PYTHON_MAIN
    )


def test_unrelated_comparison(analyzer):

    result = analyzer.analyze(
        make_context({
            "utils.py": (
                'if __name__ != "__main__":\n'
                '    pass'
            )
        })
    )

    assert result.total_entry_points == 0


def test_python_annotated_assignment(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": (
                "from fastapi import FastAPI\n"
                "app: FastAPI = FastAPI()"
            )
        })
    )

    assert result.entry_points[0].symbol == "app"


def test_unresolved_constructor(analyzer):

    result = analyzer.analyze(
        make_context({
            "utils.py": "app = FastAPI()"
        })
    )

    assert result.total_entry_points == 0


def test_python_comment_not_detected(analyzer):

    result = analyzer.analyze(
        make_context({
            "utils.py": (
                "# from fastapi import FastAPI\n"
                "# app = FastAPI()"
            )
        })
    )

    assert result.total_entry_points == 0


def test_streamlit_detection(analyzer):

    result = analyzer.analyze(
        make_context({
            "dashboard.py": (
                "import streamlit as st\n"
                "st.title('Dashboard')"
            )
        })
    )

    assert result.entry_points[0].entry_type == (
        EntryPointType.STREAMLIT
    )


def test_react_detection(analyzer):

    result = analyzer.analyze(
        make_context({
            "src/main.jsx": (
                "import { createRoot } from "
                "'react-dom/client';\n"
                "createRoot(document.getElementById('root'))"
                ".render(<App />);"
            )
        })
    )

    assert result.entry_points[0].entry_type == (
        EntryPointType.REACT
    )

    assert result.entry_points[0].confidence == (
        EntryPointConfidence.MEDIUM
    )


def test_react_import_only(analyzer):

    result = analyzer.analyze(
        make_context({
            "src/utils.js": (
                "import { createRoot } "
                "from 'react-dom/client';"
            )
        })
    )

    assert result.total_entry_points == 0


def test_node_main(analyzer):

    result = analyzer.analyze(
        make_context({
            "package.json": (
                '{"main": "server.js"}'
            )
        })
    )

    assert result.entry_points[0].entry_type == (
        EntryPointType.NODE_MAIN
    )


def test_npm_startup_scripts(analyzer):

    result = analyzer.analyze(
        make_context({
            "package.json": (
                '{"scripts": {'
                '"dev": "vite",'
                '"start": "node server.js",'
                '"build": "vite build"'
                '}}'
            )
        })
    )

    assert result.total_entry_points == 2

    assert {
        entry.symbol
        for entry in result.entry_points
    } == {"dev", "start"}


def test_python_cli(analyzer):

    result = analyzer.analyze(
        make_context({
            "pyproject.toml": (
                '[project.scripts]\n'
                'codepulse = "codepulse.cli:main"'
            )
        })
    )

    assert result.entry_points[0].entry_type == (
        EntryPointType.PYTHON_CLI
    )

    assert result.entry_points[0].symbol == (
        "codepulse"
    )


def test_docker_instructions(analyzer):

    result = analyzer.analyze(
        make_context({
            "Dockerfile": (
                "FROM python:3.13\n"
                'ENTRYPOINT ["python"]\n'
                'CMD ["main.py"]'
            )
        })
    )

    assert result.total_entry_points == 2

    assert {
        entry.entry_type
        for entry in result.entry_points
    } == {
        EntryPointType.DOCKER_CMD,
        EntryPointType.DOCKER_ENTRYPOINT
    }


def test_docker_comment(analyzer):

    result = analyzer.analyze(
        make_context({
            "Dockerfile": (
                '# CMD ["python", "main.py"]'
            )
        })
    )

    assert result.total_entry_points == 0


def test_conventional_filename(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": "print('Hello')"
        })
    )

    entry = result.entry_points[0]

    assert entry.entry_type == (
        EntryPointType.CONVENTIONAL
    )

    assert entry.confidence == (
        EntryPointConfidence.LOW
    )

    assert entry.content_verified is False


def test_missing_content(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": None
        })
    )

    assert result.missing_files == 1

    assert result.status == AnalysisStatus.PARTIAL

    assert result.total_entry_points == 1


@pytest.mark.parametrize(
    "path,content",
    [
        ("main.py", "def broken("),
        ("package.json", "{invalid"),
        ("pyproject.toml", "[invalid")
    ]
)
def test_invalid_content(
    analyzer,
    path,
    content
):

    result = analyzer.analyze(
        make_context({
            path: content
        })
    )

    assert result.failed_files == 1

    assert result.status == AnalysisStatus.PARTIAL


@pytest.mark.parametrize(
    "path",
    [
        "tests/main.py",
        "test_main.py",
        ".venv/main.py",
        "node_modules/example/index.js"
    ]
)
def test_excluded_files(analyzer, path):

    result = analyzer.analyze(
        make_context({
            path: (
                "from fastapi import FastAPI\n"
                "app = FastAPI()"
            )
        })
    )

    assert result.total_candidate_files == 0

    assert result.total_entry_points == 0


def test_raw_command_not_exposed(analyzer):

    result = analyzer.analyze(
        make_context({
            "package.json": (
                '{"scripts": {'
                '"start": "TOKEN=example-secret node app.js"'
                '}}'
            )
        })
    )

    assert result.total_entry_points == 1

    assert "example-secret" not in (
        result.model_dump_json()
    )


def test_truncated_tree(analyzer):

    result = analyzer.analyze(
        make_context(
            {"main.py": ""},
            truncated=True
        )
    )

    assert result.tree_truncated is True

    assert result.status == AnalysisStatus.PARTIAL


def test_empty_repository(analyzer):

    result = analyzer.analyze(
        make_context({})
    )

    assert result.total_entry_points == 0

    assert result.status == AnalysisStatus.SUCCESS


def test_statistics_consistency(analyzer):

    result = analyzer.analyze(
        make_context({
            "main.py": (
                "from fastapi import FastAPI\n"
                "app = FastAPI()"
            ),
            "package.json": (
                '{"scripts": {"dev": "vite"}}'
            ),
            "server.py": None,
            "broken.py": "def broken("
        })
    )

    assert (
        result.analyzed_files
        + result.missing_files
        + result.failed_files
        == result.total_candidate_files
    )

    assert (
        sum(result.type_counts.values())
        == result.total_entry_points
    )

    assert (
        sum(result.confidence_counts.values())
        == result.total_entry_points
    )


def test_deterministic_results(analyzer):

    files = {
        "main.py": (
            "from fastapi import FastAPI\n"
            "app = FastAPI()"
        ),
        "package.json": (
            '{"scripts": {"dev": "vite"}}'
        )
    }

    first = analyzer.analyze(
        make_context(files)
    )

    second = analyzer.analyze(
        make_context(
            dict(reversed(list(files.items())))
        )
    )

    assert first.model_dump() == second.model_dump()


def test_ast_limit(analyzer, monkeypatch):

    monkeypatch.setattr(
        "app.analyzers.entry_point_analyzer.MAX_AST_NODES",
        1
    )

    result = analyzer.analyze(
        make_context({
            "utils.py": "x = 1"
        })
    )

    assert result.failed_files == 1

    assert result.status == AnalysisStatus.PARTIAL


def test_entry_point_limit(analyzer, monkeypatch):

    monkeypatch.setattr(
        "app.analyzers.entry_point_analyzer.MAX_ENTRY_POINTS",
        1
    )

    result = analyzer.analyze(
        make_context({
            "package.json": (
                '{"scripts": {'
                '"dev": "vite",'
                '"start": "node app.js"'
                '}}'
            )
        })
    )

    assert result.total_entry_points == 1

    assert result.results_truncated is True

    assert result.status == AnalysisStatus.PARTIAL