import base64
import hashlib

from unittest.mock import Mock

import pytest

from fastapi.testclient import TestClient

from app.main import app

from app.api.dependencies import get_github_client

from app.integrations.github.client import GitHubClient

from app.services.intelligence_service import (
    RepositoryIntelligenceService
)


REPOSITORY_URL = "https://github.com/example/sample"

COMMIT_SHA = "a" * 40

TREE_SHA = "b" * 40

ENDPOINT = "/api/v1/repositories/intelligence"


FILES = {
    "requirements.txt": "fastapi>=0.100\n",
    "app/__init__.py": "",
    "app/main.py": (
        "from fastapi import FastAPI\n"
        "from app.utils import helper\n"
        "app = FastAPI()\n"
        "\n"
        "def health():\n"
        "    return helper()\n"
    ),
    "app/utils.py": (
        "def helper():\n"
        "    return {'status': 'ok'}\n"
    ),
    "README.md": "# Sample application",
    ".env": "SECRET_KEY=private-test-secret"
}


def create_blob(content):

    raw = content.encode("utf-8")

    header = f"blob {len(raw)}\0".encode()

    sha = hashlib.sha1(
        header + raw,
        usedforsecurity=False
    ).hexdigest()

    return {
        "sha": sha,
        "size": len(raw),
        "encoding": "base64",
        "content": base64.b64encode(raw).decode()
    }

@pytest.fixture
def github_client():

    client = Mock(spec=GitHubClient)

    repository = {
        "id": 100,
        "name": "sample",
        "full_name": "example/sample",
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
        "size": 10,
        "stargazers_count": 0,
        "forks_count": 0,
        "open_issues_count": 0,
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z",
        "pushed_at": "2026-01-01T00:00:00Z"
    }

    blobs = {}

    entries = []

    for path, content in FILES.items():

        blob = create_blob(content)

        blobs[blob["sha"]] = blob

        entries.append({
            "path": path,
            "mode": "100644",
            "type": "blob",
            "sha": blob["sha"],
            "size": blob["size"]
        })

    prefix = "/repos/example/sample"

    responses = {
        prefix: repository,

        f"{prefix}/languages": {
            "Python": 200
        },

        f"{prefix}/branches/main": {
            "name": "main",
            "protected": False,
            "commit": {
                "sha": COMMIT_SHA
            }
        },

        f"{prefix}/commits/{COMMIT_SHA}": {
            "sha": COMMIT_SHA,
            "html_url": (
                f"{REPOSITORY_URL}/commit/{COMMIT_SHA}"
            ),
            "commit": {
                "message": "Initial commit",
                "tree": {
                    "sha": TREE_SHA
                },
                "author": {
                    "name": "Developer",
                    "email": "developer@example.com",
                    "date": "2026-01-01T00:00:00Z"
                },
                "committer": {
                    "date": "2026-01-01T00:00:00Z"
                }
            }
        },

        f"{prefix}/git/trees/{TREE_SHA}": {
            "sha": TREE_SHA,
            "tree": entries,
            "truncated": False
        }
    }

    for sha, blob in blobs.items():

        responses[
            f"{prefix}/git/blobs/{sha}"
        ] = blob

    def get_response(endpoint, params=None):

        return responses[endpoint]

    client.get.side_effect = get_response

    return client

@pytest.fixture
def service(github_client):

    return RepositoryIntelligenceService(
        github_client
    )


@pytest.fixture
def report(service):

    return service.analyze_repository(
        REPOSITORY_URL
    )


@pytest.fixture
def api_client(github_client):

    app.dependency_overrides[
        get_github_client
    ] = lambda: github_client

    try:

        with TestClient(app) as client:

            yield client

    finally:

        app.dependency_overrides.pop(
            get_github_client,
            None
        )

def test_complete_pipeline(report):

    assert report.summary.total_analyzers == 8

    assert report.summary.failed_analyzers == 0

    assert report.snapshot.commit.sha == COMMIT_SHA


def test_language_detection(report):

    assert report.analyses.language.primary_language == (
        "Python"
    )


def test_framework_detection(report):

    names = {
        framework.name
        for framework in report.analyses.framework.frameworks
    }

    assert "FastAPI" in names


def test_dependency_detection(report):

    names = {
        dependency.name
        for dependency in report.analyses.dependency.dependencies
    }

    assert "fastapi" in names


def test_project_structure(report):

    assert report.analyses.structure.project_type.value == (
        "backend"
    )


def test_symbol_extraction(report):

    files = {
        item.path
        for item in report.analyses.python_symbols.files
    }

    assert "app/main.py" in files

    assert "app/utils.py" in files


def test_internal_dependency_graph(report):

    edges = {
        (edge.source_path, edge.target_path)
        for edge in report.analyses.dependency_graph.edges
    }

    assert (
        "app/main.py",
        "app/utils.py"
    ) in edges


def test_sensitive_file_not_downloaded(
    report,
    github_client
):

    secret_sha = create_blob(
        FILES[".env"]
    )["sha"]

    endpoints = [
        call.args[0]
        for call in github_client.get.call_args_list
    ]

    assert not any(
        secret_sha in endpoint
        for endpoint in endpoints
    )


def test_sensitive_content_not_exposed(report):

    assert "private-test-secret" not in (
        report.model_dump_json()
    )


def test_no_duplicate_blob_requests(
    report,
    github_client
):

    endpoints = [
        call.args[0]
        for call in github_client.get.call_args_list
        if "/git/blobs/" in call.args[0]
    ]

    assert len(endpoints) == len(set(endpoints))


def test_commit_pinned_tree(
    report,
    github_client
):

    endpoints = [
        call.args[0]
        for call in github_client.get.call_args_list
    ]

    assert (
        f"/repos/example/sample/git/trees/{TREE_SHA}"
        in endpoints
    )


def test_successful_api_response(api_client):

    response = api_client.post(
        ENDPOINT,
        json={
            "repository_url": REPOSITORY_URL
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["summary"]["total_analyzers"] == 8

    assert data["summary"]["failed_analyzers"] == 0

    assert len(data["analyses"]) == 8


def test_api_preserves_analyzer_fields(api_client):

    response = api_client.post(
        ENDPOINT,
        json={
            "repository_url": REPOSITORY_URL
        }
    )

    assert response.status_code == 200

    analyses = response.json()["analyses"]

    assert "primary_language" in analyses["language"]

    assert "frameworks" in analyses["framework"]

    assert "dependencies" in analyses["dependency"]

    assert "nodes" in analyses["dependency_graph"]

    assert "edges" in analyses["dependency_graph"]


def test_report_serialization(report):

    data = report.model_dump(mode="json")

    assert data["report_version"] == "1.0.0"

    assert data["duration_ms"] >= 0

    assert data["snapshot"]["commit"]["sha"] == COMMIT_SHA