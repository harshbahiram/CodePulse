from unittest.mock import Mock

import pytest

from app.integrations.github.client import (
    GitHubClient
)

from app.services.repository_context_service import (
    RepositoryContextService
)

from app.schemas.repository_tree import (
    RepositoryTreeEntry
)


@pytest.fixture
def service():

    return RepositoryContextService(
        Mock(spec=GitHubClient)
    )


def make_entry(path, size=100):

    return RepositoryTreeEntry(
        path=path,
        mode="100644",
        type="blob",
        sha="a" * 40,
        size=size
    )


@pytest.mark.parametrize(
    "path",
    [
        "requirements.txt",
        "requirements-dev.txt",
        "pyproject.toml",
        "package.json",
        "app/main.py",
        "src/index.ts",
        "Dockerfile",
        "Dockerfile.dev"
    ]
)
def test_content_candidates(service, path):

    assert service._is_content_candidate(
        make_entry(path)
    )


@pytest.mark.parametrize(
    "path",
    [
        "README.md",
        "image.png",
        "LICENSE",
        "poetry.lock"
    ]
)
def test_non_candidate_files(service, path):

    assert not service._is_content_candidate(
        make_entry(path)
    )


def test_manifest_priority(service):

    manifest = make_entry(
        "requirements.txt"
    )

    source = make_entry(
        "app/utils.py"
    )

    assert service._get_priority(manifest) < (
        service._get_priority(source)
    )


def test_entry_point_priority(service):

    main = make_entry("app/main.py")

    source = make_entry("app/utils.py")

    assert service._get_priority(main) < (
        service._get_priority(source)
    )


def test_deterministic_priority(service):

    files = [
        make_entry("app/z.py"),
        make_entry("app/a.py")
    ]

    result = sorted(
        files,
        key=service._get_priority
    )

    assert result[0].path == "app/a.py"