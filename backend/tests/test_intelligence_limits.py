from test_intelligence_integration import (
    github_client,
    REPOSITORY_URL
)

from app.services.repository_context_service import (
    RepositoryContextService
)

from app.integrations.github.exceptions import (
    GitHubRateLimitError,
    GitHubConnectionError
)


POLICY_MODULE = (
    "app.services.repository_context_service"
)


def test_file_count_limit(
    github_client,
    monkeypatch
):

    monkeypatch.setattr(
        f"{POLICY_MODULE}.MAX_INTELLIGENCE_FILES",
        1
    )

    service = RepositoryContextService(
        github_client
    )

    result = service.build_context(
        REPOSITORY_URL
    )

    assert result.statistics.attempted_files == 1

    assert result.statistics.downloaded_files == 1

    assert result.statistics.limit_reached

    assert result.statistics.skipped_files > 0


def test_byte_limit(
    github_client,
    monkeypatch
):

    monkeypatch.setattr(
        f"{POLICY_MODULE}.MAX_INTELLIGENCE_BYTES",
        1
    )

    service = RepositoryContextService(
        github_client
    )

    result = service.build_context(
        REPOSITORY_URL
    )

    assert result.statistics.downloaded_bytes <= 1

    assert result.statistics.limit_reached

    assert result.statistics.attempted_files == 0


def test_failed_download_counts_as_attempt(
    github_client,
    monkeypatch
):

    monkeypatch.setattr(
        f"{POLICY_MODULE}.MAX_INTELLIGENCE_FILES",
        1
    )

    service = RepositoryContextService(
        github_client
    )

    def fail_download(*args, **kwargs):

        raise GitHubConnectionError(
            "Connection failed"
        )

    monkeypatch.setattr(
        service.content_service,
        "get_file_content",
        fail_download
    )

    result = service.build_context(
        REPOSITORY_URL
    )

    assert result.statistics.attempted_files == 1

    assert result.statistics.failed_files == 1

    assert result.statistics.downloaded_files == 0


def test_rate_limit_stops_downloads(
    github_client,
    monkeypatch
):

    service = RepositoryContextService(
        github_client
    )

    def fail_download(*args, **kwargs):

        raise GitHubRateLimitError(
            "Rate limit exceeded"
        )

    monkeypatch.setattr(
        service.content_service,
        "get_file_content",
        fail_download
    )

    result = service.build_context(
        REPOSITORY_URL
    )

    assert result.statistics.attempted_files == 1

    assert result.statistics.failed_files == 1

    assert result.statistics.skipped_files > 0

    assert any(
        warning.code == "GITHUB_RATE_LIMIT_REACHED"
        for warning in result.warnings
    )


def test_retrieval_statistics_consistency(
    github_client
):

    service = RepositoryContextService(
        github_client
    )

    result = service.build_context(
        REPOSITORY_URL
    )

    stats = result.statistics

    assert stats.eligible_files == (
        stats.attempted_files
        + stats.skipped_files
    )

    assert stats.attempted_files == (
        stats.downloaded_files
        + stats.failed_files
    )

    assert stats.downloaded_files == len(
        result.context.file_contents
    )

    assert stats.downloaded_bytes == sum(
        content.size
        for content in result.context.file_contents.values()
    )