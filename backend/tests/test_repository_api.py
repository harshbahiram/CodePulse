from unittest.mock import Mock

import pytest

from fastapi.testclient import TestClient

from app.main import app
from app.api.dependencies import get_github_client

from app.integrations.github.client import GitHubClient

from app.integrations.github.exceptions import (
    GitHubNotFoundError,
    GitHubAuthenticationError,
    GitHubRateLimitError,
    GitHubConnectionError,
    GitHubPermissionError
)


BASE_URL = "/api/v1/repositories"

REQUEST_DATA = {
    "repository_url": "https://github.com/fastapi/fastapi"
}


@pytest.fixture
def mock_github_client():

    return Mock(spec=GitHubClient)


@pytest.fixture
def client(mock_github_client):

    app.dependency_overrides[get_github_client] = (
        lambda: mock_github_client
    )

    try:
        with TestClient(app) as test_client:
            yield test_client

    finally:
        app.dependency_overrides.pop(
            get_github_client,
            None
        )


@pytest.mark.parametrize(
    "endpoint",
    [
        "/metadata",
        "/branches",
        "/snapshot",
        "/tree",
        "/files"
    ]
)
def test_invalid_repository_url(
    client,
    mock_github_client,
    endpoint
):

    response = client.post(
        BASE_URL + endpoint,
        json={
            "repository_url": "https://google.com"
        }
    )

    assert response.status_code == 422

    mock_github_client.get.assert_not_called()


def test_missing_repository_url(client):

    response = client.post(
        BASE_URL + "/metadata",
        json={}
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "exception,expected_status",
    [
        (GitHubNotFoundError, 404),
        (GitHubAuthenticationError, 502),
        (GitHubPermissionError, 502),
        (GitHubRateLimitError, 503),
        (GitHubConnectionError, 503)
    ]
)
def test_github_exception_mapping(
    client,
    mock_github_client,
    exception,
    expected_status
):

    mock_github_client.get.side_effect = exception(
        "Internal upstream error"
    )

    response = client.post(
        BASE_URL + "/metadata",
        json=REQUEST_DATA
    )

    assert response.status_code == expected_status

    assert "detail" in response.json()

    assert "Internal upstream error" not in response.text


def test_private_repository(
    client,
    mock_github_client
):

    mock_github_client.get.return_value = {
        "private": True
    }

    response = client.post(
        BASE_URL + "/metadata",
        json=REQUEST_DATA
    )

    assert response.status_code == 403


def test_invalid_repository_data(
    client,
    mock_github_client
):

    mock_github_client.get.return_value = []

    response = client.post(
        BASE_URL + "/metadata",
        json=REQUEST_DATA
    )

    assert response.status_code == 502