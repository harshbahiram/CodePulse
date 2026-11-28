import base64
import hashlib

from unittest.mock import Mock

import pytest

from fastapi.testclient import TestClient

from app.main import app
from app.api.dependencies import get_github_client
from app.integrations.github.client import GitHubClient
from app.integrations.github.exceptions import GitHubNotFoundError

from app.services.repository_service import RepositoryService
from app.services.repository_tree_service import RepositoryTreeService
from app.services.file_filter_service import FileFilterService
from app.services.file_content_service import FileContentService


BASE_URL = "/api/v1/repositories"

REPOSITORY_URL = "https://github.com/example/demo"

REPOSITORY_ENDPOINT = "/repos/example/demo"

COMMIT_SHA = "a" * 40

TREE_SHA = "b" * 40

SOURCE_CONTENT = b"def greet():\n    return 'Hello CodePulse'\n"

SOURCE_SHA = hashlib.sha1(
    f"blob {len(SOURCE_CONTENT)}\0".encode()
    + SOURCE_CONTENT,
    usedforsecurity=False
).hexdigest()


@pytest.fixture
def repository_data():

    return {
        "id": 12345,
        "name": "demo",
        "full_name": "example/demo",
        "description": "Integration test repository",

        "owner": {
            "login": "example",
            "avatar_url": "https://github.com/example.png",
            "html_url": "https://github.com/example",
            "type": "User"
        },

        "html_url": REPOSITORY_URL,
        "clone_url": REPOSITORY_URL + ".git",

        "private": False,
        "fork": False,
        "archived": False,

        "default_branch": "main",
        "language": "Python",
        "size": 100,

        "stargazers_count": 10,
        "forks_count": 2,
        "open_issues_count": 1,

        "created_at": "2026-01-01T10:00:00Z",
        "updated_at": "2026-01-02T10:00:00Z",
        "pushed_at": "2026-01-02T10:00:00Z"
    }


@pytest.fixture
def branch_data():

    return {
        "name": "main",
        "commit": {
            "sha": COMMIT_SHA
        },
        "protected": False
    }


@pytest.fixture
def commit_data():

    return {
        "sha": COMMIT_SHA,

        "commit": {
            "message": "Initial commit",

            "tree": {
                "sha": TREE_SHA
            },

            "author": {
                "name": "Developer",
                "email": "developer@example.com"
            },

            "committer": {
                "date": "2026-01-02T10:00:00Z"
            }
        },

        "html_url": (
            f"{REPOSITORY_URL}/commit/{COMMIT_SHA}"
        )
    }


@pytest.fixture
def tree_data():

    return {
        "sha": TREE_SHA,
        "truncated": False,

        "tree": [
            {
                "path": "src",
                "mode": "040000",
                "type": "tree",
                "sha": "c" * 40
            },
            {
                "path": "src/main.py",
                "mode": "100644",
                "type": "blob",
                "sha": SOURCE_SHA,
                "size": len(SOURCE_CONTENT)
            },
            {
                "path": "README.md",
                "mode": "100644",
                "type": "blob",
                "sha": "d" * 40,
                "size": 100
            },
            {
                "path": ".env",
                "mode": "100644",
                "type": "blob",
                "sha": "e" * 40,
                "size": 50
            },
            {
                "path": "image.png",
                "mode": "100644",
                "type": "blob",
                "sha": "f" * 40,
                "size": 500
            }
        ]
    }

@pytest.fixture
def github_client(
    repository_data,
    branch_data,
    commit_data,
    tree_data
):

    client = Mock(spec=GitHubClient)

    responses = {
        REPOSITORY_ENDPOINT: repository_data,

        f"{REPOSITORY_ENDPOINT}/languages": {
            "Python": 1000,
            "HTML": 200
        },

        f"{REPOSITORY_ENDPOINT}/branches": [
            branch_data
        ],

        f"{REPOSITORY_ENDPOINT}/branches/main":
            branch_data,

        f"{REPOSITORY_ENDPOINT}/commits/{COMMIT_SHA}":
            commit_data,

        f"{REPOSITORY_ENDPOINT}/git/trees/{TREE_SHA}":
            tree_data,

        f"{REPOSITORY_ENDPOINT}/git/blobs/{SOURCE_SHA}": {
            "sha": SOURCE_SHA,
            "size": len(SOURCE_CONTENT),
            "encoding": "base64",
            "content": base64.b64encode(
                SOURCE_CONTENT
            ).decode("ascii")
        }
    }

    def mock_get(endpoint, params=None):

        if endpoint not in responses:
            raise GitHubNotFoundError(
                "Mock GitHub resource not found"
            )

        return responses[endpoint]

    client.get.side_effect = mock_get

    return client


@pytest.fixture
def api_client(github_client):

    app.dependency_overrides[get_github_client] = (
        lambda: github_client
    )

    try:
        with TestClient(app) as client:
            yield client

    finally:
        app.dependency_overrides.pop(
            get_github_client,
            None
        )

def test_metadata_integration(api_client):

    response = api_client.post(
        BASE_URL + "/metadata",
        json={
            "repository_url": REPOSITORY_URL
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["repository"]["full_name"] == "example/demo"

    assert data["repository"]["language"] == "Python"

    assert data["languages"]["total_bytes"] == 1200

    assert data["languages"]["languages"]["Python"] == 1000

def test_branches_integration(api_client):

    response = api_client.post(
        BASE_URL + "/branches",
        json={
            "repository_url": REPOSITORY_URL
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_branches"] == 1

    assert data["branches"][0]["name"] == "main"

    assert data["branches"][0]["commit_sha"] == COMMIT_SHA

    assert data["truncated"] is False

def test_snapshot_integration(api_client):

    response = api_client.post(
        BASE_URL + "/snapshot",
        json={
            "repository_url": REPOSITORY_URL,
            "branch": "main"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["branch"]["name"] == "main"

    assert data["branch"]["commit_sha"] == COMMIT_SHA

    assert data["commit"]["sha"] == COMMIT_SHA

    assert data["commit"]["tree_sha"] == TREE_SHA

def test_tree_integration(api_client):

    response = api_client.post(
        BASE_URL + "/tree",
        json={
            "repository_url": REPOSITORY_URL
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["commit_sha"] == COMMIT_SHA

    assert data["tree_sha"] == TREE_SHA

    assert data["statistics"]["total_entries"] == 5

    assert data["statistics"]["total_files"] == 4

    assert data["statistics"]["total_directories"] == 1

    assert data["truncated"] is False

def test_file_filter_integration(api_client):

    response = api_client.post(
        BASE_URL + "/files",
        json={
            "repository_url": REPOSITORY_URL
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["commit_sha"] == COMMIT_SHA

    assert data["tree_sha"] == TREE_SHA

    files = data["files"]

    assert files["total_selected"] == 2

    assert files["total_skipped"] == 2

    selected_paths = [
        entry["path"]
        for entry in files["selected_files"]
    ]

    assert selected_paths == [
        "src/main.py",
        "README.md"
    ]

    skipped = {
        entry["path"]: entry["reason"]
        for entry in files["skipped_files"]
    }

    assert skipped[".env"] == "sensitive_file"

    assert skipped["image.png"] == "unsupported_file"

def test_complete_repository_pipeline(github_client):

    repository_service = RepositoryService(
        github_client
    )

    tree_service = RepositoryTreeService(
        github_client
    )

    filter_service = FileFilterService()

    content_service = FileContentService(
        github_client
    )

    # Resolve repository snapshot
    snapshot = repository_service.get_repository_snapshot(
        REPOSITORY_URL
    )

    # Retrieve commit-pinned file tree
    tree = tree_service.get_repository_tree(
        snapshot
    )

    # Filter and prioritize files
    filtered = filter_service.filter_repository_files(
        tree
    )

    # Select Python source file
    python_file = next(
        (
            entry
            for entry in filtered.selected_files
            if entry.path.endswith(".py")
        ),
        None
    )

    assert python_file is not None

    # Retrieve and verify content
    result = content_service.get_file_content(
        snapshot,
        python_file
    )

    assert result.path == "src/main.py"

    assert result.sha == SOURCE_SHA

    assert result.commit_sha == COMMIT_SHA

    assert result.size == len(SOURCE_CONTENT)

    assert result.content == SOURCE_CONTENT.decode("utf-8")

    github_client.get.assert_any_call(
        f"{REPOSITORY_ENDPOINT}/git/trees/{TREE_SHA}",
        params={"recursive": 1}
    )

    github_client.get.assert_any_call(
        f"{REPOSITORY_ENDPOINT}/git/blobs/{SOURCE_SHA}"
    )

def test_nonexistent_branch_integration(api_client):

    response = api_client.post(
        BASE_URL + "/snapshot",
        json={
            "repository_url": REPOSITORY_URL,
            "branch": "nonexistent"
        }
    )

    assert response.status_code == 404

    assert response.json()["detail"] == (
        "Repository branch not found"
    )

def test_truncated_tree_integration(
    api_client,
    tree_data
):

    tree_data["truncated"] = True

    response = api_client.post(
        BASE_URL + "/files",
        json={
            "repository_url": REPOSITORY_URL
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["files"]["tree_truncated"] is True

def test_sensitive_file_not_downloaded(
    github_client
):

    repository_service = RepositoryService(
        github_client
    )

    tree_service = RepositoryTreeService(
        github_client
    )

    filter_service = FileFilterService()

    snapshot = repository_service.get_repository_snapshot(
        REPOSITORY_URL
    )

    tree = tree_service.get_repository_tree(
        snapshot
    )

    filtered = filter_service.filter_repository_files(
        tree
    )

    selected_paths = [
        entry.path
        for entry in filtered.selected_files
    ]

    assert ".env" not in selected_paths

    requested_endpoints = [
        call.args[0]
        for call in github_client.get.call_args_list
    ]

    sensitive_blob_endpoint = (
        f"{REPOSITORY_ENDPOINT}/git/blobs/"
        + "e" * 40
    )

    assert sensitive_blob_endpoint not in requested_endpoints