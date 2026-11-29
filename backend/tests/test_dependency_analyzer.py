import json

from unittest.mock import Mock

import pytest

from app.analyzers.dependency_analyzer import (
    DependencyAnalyzer
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus
)

from app.schemas.repository_tree import (
    RepositoryTreeEntry
)

from app.schemas.repository_file import (
    RepositoryFileContent
)


@pytest.fixture
def analyzer():

    return DependencyAnalyzer()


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
    "declaration,name,version",
    [
        ("fastapi==0.115.0", "fastapi", "==0.115.0"),
        ("Django>=5.0", "django", ">=5.0"),
        ("Flask", "flask", None),
        ("scikit_learn>=1.0", "scikit-learn", ">=1.0"),
        ("uvicorn[standard]", "uvicorn", None)
    ]
)
def test_python_requirements(
    analyzer,
    declaration,
    name,
    version
):

    result = analyzer.analyze(
        make_context({
            "requirements.txt": declaration
        })
    )

    dependency = result.dependencies[0]

    assert dependency.name == name

    assert dependency.version_constraint == version

    assert dependency.ecosystem.value == "PyPI"


def test_python_extras(analyzer):

    result = analyzer.analyze(
        make_context({
            "requirements.txt": "psycopg[binary]>=3.0"
        })
    )

    assert result.dependencies[0].extras == [
        "binary"
    ]


def test_environment_marker(analyzer):

    result = analyzer.analyze(
        make_context({
            "requirements.txt": (
                'colorama; sys_platform == "win32"'
            )
        })
    )

    assert result.dependencies[0].marker is not None


def test_development_requirements(analyzer):

    result = analyzer.analyze(
        make_context({
            "requirements-dev.txt": "pytest>=8.0"
        })
    )

    assert result.dependencies[0].scope.value == (
        "development"
    )


def test_requirements_comments(analyzer):

    result = analyzer.analyze(
        make_context({
            "requirements.txt": (
                "# Backend\n\n"
                "fastapi>=0.115 # Web framework"
            )
        })
    )

    assert result.total_dependencies == 1


def test_requirement_directive(analyzer):

    result = analyzer.analyze(
        make_context({
            "requirements.txt": "-r base.txt\nfastapi"
        })
    )

    assert result.total_dependencies == 1

    assert result.status == AnalysisStatus.PARTIAL


def test_direct_reference(analyzer):

    result = analyzer.analyze(
        make_context({
            "requirements.txt": (
                "example @ https://example.com/package.whl"
            )
        })
    )

    dependency = result.dependencies[0]

    assert dependency.is_direct_reference is True

    assert dependency.version_constraint is None

    assert "example.com" not in result.model_dump_json()


def test_pyproject_runtime(analyzer):

    result = analyzer.analyze(
        make_context({
            "pyproject.toml": (
                '[project]\n'
                'dependencies = ["fastapi>=0.115"]'
            )
        })
    )

    assert result.dependencies[0].name == "fastapi"

    assert result.dependencies[0].scope.value == (
        "runtime"
    )


def test_pyproject_optional(analyzer):

    result = analyzer.analyze(
        make_context({
            "pyproject.toml": (
                '[project.optional-dependencies]\n'
                'postgres = ["psycopg[binary]"]'
            )
        })
    )

    dependency = result.dependencies[0]

    assert dependency.scope.value == "optional"

    assert dependency.group == "postgres"


def test_dependency_groups(analyzer):

    result = analyzer.analyze(
        make_context({
            "pyproject.toml": (
                '[dependency-groups]\n'
                'dev = ["pytest>=8.0"]'
            )
        })
    )

    assert result.dependencies[0].scope.value == (
        "development"
    )


def test_build_dependencies(analyzer):

    result = analyzer.analyze(
        make_context({
            "pyproject.toml": (
                '[build-system]\n'
                'requires = ["setuptools>=68"]'
            )
        })
    )

    assert result.dependencies[0].scope.value == (
        "build"
    )


def test_poetry_dependencies(analyzer):

    result = analyzer.analyze(
        make_context({
            "pyproject.toml": (
                '[tool.poetry.dependencies]\n'
                'python = "^3.12"\n'
                'django = "^5.0"'
            )
        })
    )

    assert result.total_dependencies == 1

    assert result.dependencies[0].name == "django"

    assert result.dependencies[0].version_constraint == (
        "^5.0"
    )


def test_pipfile_dependencies(analyzer):

    result = analyzer.analyze(
        make_context({
            "Pipfile": (
                '[packages]\n'
                'flask = "*"\n'
                '[dev-packages]\n'
                'pytest = "*"'
            )
        })
    )

    assert result.total_dependencies == 2

    assert result.scope_counts == {
        "development": 1,
        "runtime": 1
    }


@pytest.mark.parametrize(
    "section,scope",
    [
        ("dependencies", "runtime"),
        ("devDependencies", "development"),
        ("optionalDependencies", "optional"),
        ("peerDependencies", "peer")
    ]
)
def test_npm_scopes(
    analyzer,
    section,
    scope
):

    result = analyzer.analyze(
        make_context({
            "package.json": json.dumps({
                section: {
                    "react": "^19.0.0"
                }
            })
        })
    )

    dependency = result.dependencies[0]

    assert dependency.name == "react"

    assert dependency.scope.value == scope

    assert dependency.ecosystem.value == "npm"


def test_npm_scoped_package(analyzer):

    result = analyzer.analyze(
        make_context({
            "package.json": json.dumps({
                "dependencies": {
                    "@angular/core": "^19.0.0"
                }
            })
        })
    )

    assert result.dependencies[0].name == (
        "@angular/core"
    )


def test_npm_direct_reference(analyzer):

    result = analyzer.analyze(
        make_context({
            "package.json": json.dumps({
                "dependencies": {
                    "example": "file:../private-package"
                }
            })
        })
    )

    assert result.dependencies[0].is_direct_reference

    assert result.dependencies[0].version_constraint is None


def test_maven_dependency(analyzer):

    result = analyzer.analyze(
        make_context({
            "pom.xml": """
            <project xmlns="http://maven.apache.org/POM/4.0.0">
                <dependencies>
                    <dependency>
                        <groupId>org.example</groupId>
                        <artifactId>example</artifactId>
                        <version>1.0.0</version>
                        <scope>test</scope>
                    </dependency>
                </dependencies>
            </project>
            """
        })
    )

    dependency = result.dependencies[0]

    assert dependency.name == "org.example:example"

    assert dependency.version_constraint == "1.0.0"

    assert dependency.scope.value == "development"


def test_maven_property_version(analyzer):

    result = analyzer.analyze(
        make_context({
            "pom.xml": """
            <project>
                <dependencies>
                    <dependency>
                        <groupId>org.example</groupId>
                        <artifactId>example</artifactId>
                        <version>${example.version}</version>
                    </dependency>
                </dependencies>
            </project>
            """
        })
    )

    assert result.dependencies[0].version_constraint == (
        "${example.version}"
    )


@pytest.mark.parametrize(
    "path,content",
    [
        ("package.json", "{invalid"),
        ("pyproject.toml", "[invalid"),
        ("pom.xml", "<project>"),
        ("package.json", "[]")
    ]
)
def test_invalid_manifest(
    analyzer,
    path,
    content
):

    result = analyzer.analyze(
        make_context({
            path: content
        })
    )

    assert result.failed_manifests == 1

    assert result.status == AnalysisStatus.PARTIAL


def test_missing_manifest(analyzer):

    result = analyzer.analyze(
        make_context({
            "requirements.txt": None
        })
    )

    assert result.missing_manifests == 1

    assert result.status == AnalysisStatus.PARTIAL


def test_ignored_directory(analyzer):

    result = analyzer.analyze(
        make_context({
            "node_modules/example/package.json": (
                '{"dependencies": {"react": "^19"}}'
            ),
            "requirements.txt": "fastapi"
        })
    )

    assert result.total_manifests == 1

    assert result.total_dependencies == 1


def test_unique_package_count(analyzer):

    result = analyzer.analyze(
        make_context({
            "backend/requirements.txt": "fastapi",
            "requirements-dev.txt": "fastapi\npytest"
        })
    )

    assert result.total_dependencies == 3

    assert result.unique_packages == 2


def test_truncated_tree(analyzer):

    result = analyzer.analyze(
        make_context(
            {"requirements.txt": "fastapi"},
            truncated=True
        )
    )

    assert result.status == AnalysisStatus.PARTIAL

    assert result.tree_truncated is True


def test_empty_repository(analyzer):

    result = analyzer.analyze(
        make_context({})
    )

    assert result.total_dependencies == 0

    assert result.total_manifests == 0

    assert result.status == AnalysisStatus.SUCCESS


def test_deterministic_results(analyzer):

    files = {
        "requirements.txt": "fastapi\nsqlalchemy",
        "package.json": (
            '{"dependencies": {"react": "^19"}}'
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


def test_xml_entity_rejection(analyzer):

    result = analyzer.analyze(
        make_context({
            "pom.xml": (
                '<!DOCTYPE project ['
                '<!ENTITY example "value">]>'
                '<project/>'
            )
        })
    )

    assert result.failed_manifests == 1

    assert result.status == AnalysisStatus.PARTIAL