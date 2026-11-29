from unittest.mock import Mock, patch

import pytest

from fastapi.testclient import TestClient

from app.main import app

from app.api.dependencies import (
    get_github_client
)

from app.integrations.github.exceptions import (
    GitHubNotFoundError,
    GitHubRateLimitError
)


ENDPOINT = "/api/v1/repositories/intelligence"


@pytest.fixture
def client():

    app.dependency_overrides[
        get_github_client
    ] = lambda: Mock()

    try:

        with TestClient(app) as instance:

            yield instance

    finally:

        app.dependency_overrides.pop(
            get_github_client,
            None
        )


def test_endpoint_registered(client):

    response = client.get("/openapi.json")

    assert response.status_code == 200

    assert ENDPOINT in response.json()["paths"]


@pytest.mark.parametrize(
    "url",
    [
        "https://google.com",
        "http://github.com/owner/repo",
        "https://github.com/owner",
        "https://github.com/owner/repo/issues"
    ]
)
def test_invalid_repository_url(client, url):

    response = client.post(
        ENDPOINT,
        json={
            "repository_url": url
        }
    )

    assert response.status_code == 422


def test_missing_repository_url(client):

    response = client.post(
        ENDPOINT,
        json={}
    )

    assert response.status_code == 422


def test_invalid_branch(client):

    response = client.post(
        ENDPOINT,
        json={
            "repository_url": (
                "https://github.com/fastapi/fastapi"
            ),
            "branch": ""
        }
    )

    assert response.status_code == 422


def test_repository_not_found(client):

    with patch(
        "app.api.routes.repositories."
        "RepositoryIntelligenceService"
    ) as service:

        service.return_value.analyze_repository.side_effect = (
            GitHubNotFoundError(
                "Repository not found"
            )
        )

        response = client.post(
            ENDPOINT,
            json={
                "repository_url": (
                    "https://github.com/owner/missing"
                )
            }
        )

    assert response.status_code == 404


def test_rate_limit_error(client):

    with patch(
        "app.api.routes.repositories."
        "RepositoryIntelligenceService"
    ) as service:

        service.return_value.analyze_repository.side_effect = (
            GitHubRateLimitError(
                "Rate limit exceeded"
            )
        )

        response = client.post(
            ENDPOINT,
            json={
                "repository_url": (
                    "https://github.com/fastapi/fastapi"
                )
            }
        )

    assert response.status_code == 503