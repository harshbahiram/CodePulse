from unittest.mock import Mock

import pytest

from fastapi.testclient import TestClient

from app.main import app

from app.api.dependencies import (
    get_github_client
)

from app.services.repository_quality_service import (
    RepositoryQualityService
)

from app.services.repository_context_service import (
    RepositoryContextService,
    ContextBuildResult
)

from app.schemas.intelligence_report import (
    ContentRetrievalStatistics
)

from test_code_quality_analyzer import make_context


ENDPOINT = "/api/v1/repositories/quality"

REPOSITORY_URL = (
    "https://github.com/example/project"
)


@pytest.fixture
def client():

    original_overrides = (
        app.dependency_overrides.copy()
    )

    app.dependency_overrides[
        get_github_client
    ] = lambda: Mock()

    try:

        with TestClient(app) as test_client:

            yield test_client

    finally:

        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            original_overrides
        )

@pytest.fixture
def mock_repository(monkeypatch):

    source = (
        "def add(a, b):\n"
        "    return a + b"
    )

    context = make_context({
        "main.py": source
    })

    retrieval = ContentRetrievalStatistics(
        eligible_files=1,
        attempted_files=1,
        downloaded_files=1,
        failed_files=0,
        skipped_files=0,
        downloaded_bytes=len(
            source.encode("utf-8")
        ),
        limit_reached=False
    )

    result = ContextBuildResult(
        context=context,

        statistics=retrieval,

        warnings=[]
    )

    mock_build = Mock(
        return_value=result
    )

    monkeypatch.setattr(
        RepositoryContextService,

        "build_context",

        mock_build
    )

    return mock_build

def test_quality_endpoint_success(
    client,
    mock_repository
):

    response = client.post(
        ENDPOINT,

        json={
            "repository_url": REPOSITORY_URL
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "success"

    assert data["analysis"]["statistics"]["total_rules"] == 15

    assert data["analysis"]["quality_assessment"]["score"] == 100


def test_quality_endpoint_response_structure(
    client,
    mock_repository
):

    response = client.post(
        ENDPOINT,

        json={
            "repository_url": REPOSITORY_URL
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert {
        "report_version",
        "generated_at",
        "duration_ms",
        "status",
        "snapshot",
        "tree_statistics",
        "tree_truncated",
        "content_retrieval",
        "analysis",
        "warnings"
    }.issubset(data)


def test_quality_endpoint_branch_forwarding(
    client,
    mock_repository
):

    response = client.post(
        ENDPOINT,

        json={
            "repository_url": REPOSITORY_URL,

            "branch": "development"
        }
    )

    assert response.status_code == 200

    mock_repository.assert_called_once_with(
        REPOSITORY_URL,
        "development"
    )


def test_quality_endpoint_metrics(
    client,
    mock_repository
):

    response = client.post(
        ENDPOINT,

        json={
            "repository_url": REPOSITORY_URL
        }
    )

    assert response.status_code == 200

    metrics = response.json()["analysis"]["metrics"]

    assert metrics["total_files"] == 1

    assert metrics["total_functions"] == 1

    assert metrics["total_lines"] == 2

def test_missing_repository_url(
    client,
    mock_repository
):

    response = client.post(
        ENDPOINT,
        json={}
    )

    assert response.status_code == 422

    mock_repository.assert_not_called()


@pytest.mark.parametrize(
    "url",
    [
        "",
        "invalid-url",
        "not-a-repository"
    ]
)
def test_invalid_repository_url(
    client,
    mock_repository,
    url
):

    response = client.post(
        ENDPOINT,

        json={
            "repository_url": url
        }
    )

    assert response.status_code == 422

    mock_repository.assert_not_called()


def test_invalid_branch_type(
    client,
    mock_repository
):

    response = client.post(
        ENDPOINT,

        json={
            "repository_url": REPOSITORY_URL,

            "branch": {
                "name": "main"
            }
        }
    )

    assert response.status_code == 422

    mock_repository.assert_not_called()


def test_get_method_not_allowed(client):

    response = client.get(
        ENDPOINT
    )

    assert response.status_code == 405

def test_analyzer_failure_response(
    client,
    mock_repository,
    monkeypatch
):

    def fail_analysis(self, context):

        raise RuntimeError(
            "Sensitive internal error"
        )

    from app.analyzers.quality.code_quality_analyzer import (
        CodeQualityAnalyzer
    )

    monkeypatch.setattr(
        CodeQualityAnalyzer,

        "analyze",

        fail_analysis
    )

    response = client.post(
        ENDPOINT,

        json={
            "repository_url": REPOSITORY_URL
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "failed"

    assert data["analysis"]["status"] == "failed"

    assert "Sensitive internal error" not in response.text


def test_quality_endpoint_openapi(client):

    response = client.get(
        "/openapi.json"
    )

    assert response.status_code == 200

    paths = response.json()["paths"]

    assert ENDPOINT in paths

    assert "post" in paths[ENDPOINT]

