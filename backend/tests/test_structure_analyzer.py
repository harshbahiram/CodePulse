from unittest.mock import Mock

import pytest

from app.analyzers.structure_analyzer import (
    StructureAnalyzer
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus
)

from app.schemas.structure import (
    ProjectType,
    RepositoryOrganization
)

from app.schemas.repository_tree import (
    RepositoryTreeEntry
)

from app.schemas.repository_file import (
    RepositoryFileContent
)


@pytest.fixture
def analyzer():

    return StructureAnalyzer()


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


def test_backend_classification(analyzer):

    context = make_context({
        "requirements.txt": "fastapi",
        "app/main.py": "from fastapi import FastAPI"
    })

    result = analyzer.analyze(context)

    assert result.project_type == ProjectType.BACKEND

    assert result.organization == (
        RepositoryOrganization.SINGLE_PROJECT
    )


def test_frontend_classification(analyzer):

    context = make_context({
        "package.json": (
            '{"dependencies": {"react": "^19"}}'
        ),
        "src/App.jsx": None
    })

    result = analyzer.analyze(context)

    assert result.project_type == ProjectType.FRONTEND


def test_full_stack_classification(analyzer):

    context = make_context({
        "backend/requirements.txt": "fastapi",
        "backend/main.py": "import fastapi",
        "frontend/package.json": (
            '{"dependencies": {"react": "^19"}}'
        )
    })

    result = analyzer.analyze(context)

    assert result.project_type == ProjectType.FULL_STACK

    assert result.organization == (
        RepositoryOrganization.MULTI_PROJECT
    )

    assert len(result.project_roots) == 2


def test_machine_learning_classification(analyzer):

    context = make_context({
        "requirements.txt": "torch",
        "src/train.py": "import torch"
    })

    result = analyzer.analyze(context)

    assert result.project_type == (
        ProjectType.MACHINE_LEARNING
    )


def test_infrastructure_classification(analyzer):

    context = make_context({
        "terraform/main.tf": None
    })

    result = analyzer.analyze(context)

    assert result.project_type == (
        ProjectType.INFRASTRUCTURE
    )

    assert result.has_infrastructure is True


def test_application_classification(analyzer):

    context = make_context({
        "requirements.txt": "streamlit"
    })

    result = analyzer.analyze(context)

    assert result.project_type == (
        ProjectType.APPLICATION
    )


def test_library_classification(analyzer):

    context = make_context({
        "package.json": (
            '{"name": "example-library",'
            '"exports": "./index.js"}'
        ),
        "index.js": None
    })

    result = analyzer.analyze(context)

    assert result.project_type == ProjectType.LIBRARY


def test_nextjs_full_stack(analyzer):

    context = make_context({
        "package.json": (
            '{"dependencies": {"next": "^15"}}'
        )
    })

    result = analyzer.analyze(context)

    assert result.project_type == ProjectType.FULL_STACK


def test_monorepo_detection(analyzer):

    context = make_context({
        "pnpm-workspace.yaml": None,
        "apps/web/package.json": "{}",
        "apps/api/package.json": "{}",
        "packages/shared/package.json": "{}"
    })

    result = analyzer.analyze(context)

    assert result.organization == (
        RepositoryOrganization.MONOREPO
    )

    assert len(result.project_roots) == 3


def test_npm_workspace_detection(analyzer):

    context = make_context({
        "package.json": (
            '{"workspaces": ["packages/*"]}'
        ),
        "packages/shared/package.json": "{}"
    })

    result = analyzer.analyze(context)

    assert result.organization == (
        RepositoryOrganization.MONOREPO
    )


def test_multiple_manifests_same_root(analyzer):

    context = make_context({
        "requirements.txt": "fastapi",
        "pyproject.toml": (
            '[project]\n'
            'dependencies = ["fastapi"]'
        )
    })

    result = analyzer.analyze(context)

    assert len(result.project_roots) == 1

    assert result.project_roots[0].path == "."


def test_component_classification(analyzer):

    context = make_context({
        "backend/requirements.txt": "fastapi",
        "frontend/package.json": (
            '{"dependencies": {"react": "^19"}}'
        )
    })

    result = analyzer.analyze(context)

    components = {
        item.path: item
        for item in result.project_roots
    }

    assert components["backend"].project_type == (
        ProjectType.BACKEND
    )

    assert components["frontend"].project_type == (
        ProjectType.FRONTEND
    )

    assert components["backend"].ecosystems == [
        "PyPI"
    ]

    assert components["frontend"].ecosystems == [
        "npm"
    ]


def test_nearest_project_root(analyzer):

    owner = analyzer._find_owner_root(
        "packages/shared/src/main.py",
        [".", "packages/shared"]
    )

    assert owner == "packages/shared"


def test_directory_classification(analyzer):

    context = make_context({
        "app/services/auth.py": "",
        "app/routes/users.py": "",
        "tests/test_auth.py": "",
        "docs/README.md": ""
    })

    result = analyzer.analyze(context)

    roles = {
        directory.path: directory.role
        for directory in result.directories
    }

    assert roles["app/services"] == "services"

    assert roles["app/routes"] == "routing"

    assert roles["tests"] == "testing"

    assert roles["docs"] == "documentation"


def test_recursive_directory_file_count(analyzer):

    context = make_context({
        "app/main.py": "",
        "app/services/auth.py": ""
    })

    result = analyzer.analyze(context)

    directories = {
        item.path: item
        for item in result.directories
    }

    assert directories["app"].file_count == 2

    assert directories["app/services"].file_count == 1


@pytest.mark.parametrize(
    "path",
    [
        "tests/example.py",
        "test_main.py",
        "main_test.py",
        "src/App.test.jsx",
        "src/App.spec.ts"
    ]
)
def test_test_file_detection(analyzer, path):

    context = make_context({
        path: ""
    })

    result = analyzer.analyze(context)

    assert result.has_tests is True

    assert result.statistics.test_files == 1


def test_documentation_detection(analyzer):

    context = make_context({
        "README.md": None,
        "docs/guide.rst": None
    })

    result = analyzer.analyze(context)

    assert result.has_documentation is True

    assert result.statistics.documentation_files == 2


def test_file_statistics(analyzer):

    context = make_context({
        "main.py": "",
        "tests/test_main.py": "",
        "requirements.txt": "fastapi",
        "README.md": None,
        "image.png": None
    })

    result = analyzer.analyze(context)

    stats = result.statistics

    assert stats.total_files == 5

    assert stats.source_files == 1

    assert stats.test_files == 1

    assert stats.configuration_files == 1

    assert stats.documentation_files == 1

    assert stats.other_files == 1


def test_ignored_directories(analyzer):

    context = make_context({
        "main.py": "",
        ".venv/lib/example.py": None,
        "node_modules/react/package.json": "{}"
    })

    result = analyzer.analyze(context)

    assert result.statistics.total_files == 1

    assert result.statistics.ignored_files == 2


def test_max_depth(analyzer):

    context = make_context({
        "app/services/auth/main.py": ""
    })

    result = analyzer.analyze(context)

    assert result.statistics.max_depth == 3


def test_truncated_tree(analyzer):

    context = make_context(
        {"main.py": ""},
        truncated=True
    )

    result = analyzer.analyze(context)

    assert result.status == AnalysisStatus.PARTIAL

    assert result.tree_truncated is True


def test_incomplete_content(analyzer):

    context = make_context({
        "requirements.txt": None,
        "main.py": None
    })

    result = analyzer.analyze(context)

    assert result.status == AnalysisStatus.PARTIAL


def test_empty_repository(analyzer):

    result = analyzer.analyze(
        make_context({})
    )

    assert result.project_type == ProjectType.UNKNOWN

    assert result.organization == (
        RepositoryOrganization.UNKNOWN
    )

    assert result.statistics.total_files == 0

    assert result.project_roots == []


def test_unknown_project_type(analyzer):

    context = make_context({
        "main.py": "print('Hello')"
    })

    result = analyzer.analyze(context)

    assert result.project_type == ProjectType.UNKNOWN


def test_reuse_existing_analysis_results(analyzer):

    context = make_context({
        "requirements.txt": "fastapi"
    })

    framework_result = (
        analyzer.framework_analyzer.analyze(context)
    )

    dependency_result = (
        analyzer.dependency_analyzer.analyze(context)
    )

    analyzer.framework_analyzer.analyze = Mock(
        side_effect=AssertionError(
            "Framework analysis should not run again"
        )
    )

    analyzer.dependency_analyzer.analyze = Mock(
        side_effect=AssertionError(
            "Dependency analysis should not run again"
        )
    )

    result = analyzer.analyze(
        context,
        framework_result=framework_result,
        dependency_result=dependency_result
    )

    assert result.project_type == ProjectType.BACKEND


def test_deterministic_results(analyzer):

    files = {
        "backend/requirements.txt": "fastapi",
        "frontend/package.json": (
            '{"dependencies": {"react": "^19"}}'
        ),
        "README.md": None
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