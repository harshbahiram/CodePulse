from datetime import datetime, timezone
from unittest.mock import Mock

import pytest

from fastapi.testclient import TestClient

from app.main import app

from app.api.dependencies import get_github_client

from app.schemas.intelligence import AnalysisStatus

from app.schemas.intelligence_report import (
    ContentRetrievalStatistics,
)

from app.schemas.security_report import (
    RepositorySecurityReport,
)

from app.services.security_service import (
    RepositorySecurityService,
)

from test_security_integration import (
    build_context,
    build_orchestrator,
    SYNTHETIC_SECRET,
)


ENDPOINT = "/api/v1/repositories/security"

REPOSITORY_URL = "https://github.com/example/project"


@pytest.fixture
def client():

    previous_overrides = dict(
        app.dependency_overrides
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
            previous_overrides
        )


def build_report():

    context = build_context()

    pipeline = build_orchestrator().analyze(
        context
    )

    return RepositorySecurityReport(
        generated_at=datetime.now(timezone.utc),
        status=pipeline.status,
        snapshot=context.snapshot,
        tree_statistics=context.tree.statistics,
        tree_truncated=context.tree.truncated,
        content_retrieval=ContentRetrievalStatistics(
            eligible_files=1,
            attempted_files=1,
            downloaded_files=1,
            failed_files=0,
            skipped_files=0,
            downloaded_bytes=len(
                context.file_contents[
                    "main.py"
                ].content.encode("utf-8")
            ),
        ),
        assessment=pipeline.assessment,
        findings=pipeline.findings,
        finding_groups=pipeline.finding_groups,
        dependency_vulnerabilities=(
            pipeline.dependency_vulnerabilities
        ),
        scanners=pipeline.scanners,
        warnings=pipeline.warnings,
        findings_truncated=pipeline.findings_truncated,
    )


def test_security_endpoint_registered():

    routes = app.openapi()["paths"]

    assert ENDPOINT in routes

    assert "post" in routes[ENDPOINT]


def test_missing_repository_url(client):

    response = client.post(
        ENDPOINT,
        json={},
    )

    assert response.status_code == 422


def test_invalid_repository_url(client):

    response = client.post(
        ENDPOINT,
        json={
            "repository_url": "invalid-url",
        },
    )

    assert response.status_code == 422


def test_invalid_branch_type(client):

    response = client.post(
        ENDPOINT,
        json={
            "repository_url": REPOSITORY_URL,
            "branch": ["main"],
        },
    )

    assert response.status_code == 422


def test_security_api_success(client, monkeypatch):

    report = build_report()

    analyze = Mock(return_value=report)

    monkeypatch.setattr(
        RepositorySecurityService,
        "analyze_repository",
        analyze,
    )

    response = client.post(
        ENDPOINT,
        json={
            "repository_url": REPOSITORY_URL,
            "branch": "main",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert "assessment" in data
    assert "snapshot" in data
    assert "findings" in data
    assert "scanners" in data

    analyze.assert_called_once_with(
        repository_url=REPOSITORY_URL,
        branch="main",
    )


def test_optional_branch(client, monkeypatch):

    analyze = Mock(
        return_value=build_report()
    )

    monkeypatch.setattr(
        RepositorySecurityService,
        "analyze_repository",
        analyze,
    )

    response = client.post(
        ENDPOINT,
        json={
            "repository_url": REPOSITORY_URL,
        },
    )

    assert response.status_code == 200

    analyze.assert_called_once_with(
        repository_url=REPOSITORY_URL,
        branch=None,
    )


def test_api_preserves_security_metadata(
    client,
    monkeypatch,
):

    monkeypatch.setattr(
        RepositorySecurityService,
        "analyze_repository",
        Mock(return_value=build_report()),
    )

    response = client.post(
        ENDPOINT,
        json={
            "repository_url": REPOSITORY_URL,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["findings"]

    for finding in data["findings"]:

        assert "security" in finding

        assert "scanner" in finding["security"]

        assert "references" in finding["security"]


def test_api_preserves_scanner_statistics(
    client,
    monkeypatch,
):

    monkeypatch.setattr(
        RepositorySecurityService,
        "analyze_repository",
        Mock(return_value=build_report()),
    )

    response = client.post(
        ENDPOINT,
        json={
            "repository_url": REPOSITORY_URL,
        },
    )

    assert response.status_code == 200

    scanners = response.json()["scanners"]

    assert "statistics" in scanners["custom_ast"]

    assert "statistics" in scanners["secrets"]


def test_api_does_not_expose_secret(
    client,
    monkeypatch,
):

    monkeypatch.setattr(
        RepositorySecurityService,
        "analyze_repository",
        Mock(return_value=build_report()),
    )

    response = client.post(
        ENDPOINT,
        json={
            "repository_url": REPOSITORY_URL,
        },
    )

    assert response.status_code == 200

    assert SYNTHETIC_SECRET not in response.text


def test_api_finding_counts(client, monkeypatch):

    monkeypatch.setattr(
        RepositorySecurityService,
        "analyze_repository",
        Mock(return_value=build_report()),
    )

    response = client.post(
        ENDPOINT,
        json={
            "repository_url": REPOSITORY_URL,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data["findings"]) == (
        data["assessment"]["unique_findings"]
    )

    assert len(data["finding_groups"]) == (
        data["assessment"]["unique_findings"]
    )


def test_existing_endpoints_remain_registered():

    routes = app.openapi()["paths"]

    expected = [
        "/api/v1/repositories/metadata",
        "/api/v1/repositories/tree",
        "/api/v1/repositories/files",
        "/api/v1/repositories/intelligence",
        "/api/v1/repositories/quality",
        "/api/v1/repositories/security",
    ]

    for endpoint in expected:

        assert endpoint in routes