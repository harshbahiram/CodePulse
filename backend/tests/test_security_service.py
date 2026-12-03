from types import SimpleNamespace
from unittest.mock import Mock

from app.services.security_service import (
    RepositorySecurityService,
)

from app.schemas.intelligence import AnalysisWarning

from app.schemas.intelligence_report import (
    ContentRetrievalStatistics,
)


def make_retrieval(
    downloaded=1,
    failed=0,
    skipped=0,
):

    return ContentRetrievalStatistics(
        eligible_files=downloaded + failed + skipped,
        attempted_files=downloaded + failed,
        downloaded_files=downloaded,
        failed_files=failed,
        skipped_files=skipped,
        downloaded_bytes=100 if downloaded else 0,
        limit_reached=bool(skipped),
    )


def make_service(retrieval=None):

    context_service = Mock()
    orchestrator = Mock()
    orchestrator.analyze.return_value.warnings = []

    context_service.build_context.return_value = (
        SimpleNamespace(
            context=Mock(),
            statistics=(
                retrieval
                if retrieval is not None
                else make_retrieval()
            ),
            warnings=[],
        )
    )

    service = RepositorySecurityService(
        github_client=Mock(),
        context_service=context_service,
        orchestrator=orchestrator,
    )

    return service, context_service, orchestrator


def test_service_builds_context_once(monkeypatch):

    service, context_service, orchestrator = (
        make_service()
    )

    report_factory = Mock()

    monkeypatch.setattr(
        "app.services.security_service."
        "RepositorySecurityReport",
        report_factory,
    )

    url = "https://github.com/example/project"

    service.analyze_repository(
        repository_url=url,
        branch="main",
    )

    context_service.build_context.assert_called_once_with(
        repository_url=url,
        branch="main",
    )

    orchestrator.analyze.assert_called_once_with(
        context_service.build_context.return_value.context,
        retrieval_incomplete=False,
    )

    report_factory.assert_called_once()


def test_incomplete_retrieval_propagated(monkeypatch):

    service, context_service, orchestrator = (
        make_service(
            retrieval=make_retrieval(
                downloaded=1,
                skipped=2,
            )
        )
    )

    monkeypatch.setattr(
        "app.services.security_service."
        "RepositorySecurityReport",
        Mock(),
    )

    service.analyze_repository(
        "https://github.com/example/project"
    )

    orchestrator.analyze.assert_called_once_with(
        context_service.build_context.return_value.context,
        retrieval_incomplete=True,
    )


def test_failed_retrieval_propagated(monkeypatch):

    service, context_service, orchestrator = (
        make_service(
            retrieval=make_retrieval(
                downloaded=1,
                failed=1,
            )
        )
    )

    monkeypatch.setattr(
        "app.services.security_service."
        "RepositorySecurityReport",
        Mock(),
    )

    service.analyze_repository(
        "https://github.com/example/project"
    )

    orchestrator.analyze.assert_called_once_with(
        context_service.build_context.return_value.context,
        retrieval_incomplete=True,
    )


def test_warning_deduplication():

    warning = AnalysisWarning(
        code="TEST_WARNING",
        message="Synthetic warning",
    )

    result = RepositorySecurityService._merge_warnings(
        [warning],
        [warning],
    )

    assert len(result) == 1


def test_warning_limit(monkeypatch):

    monkeypatch.setattr(
        "app.services.security_service."
        "MAX_SECURITY_WARNINGS",
        2,
    )

    warnings = [
        AnalysisWarning(
            code=f"TEST_{index}",
            message="Synthetic warning",
        )
        for index in range(5)
    ]

    result = RepositorySecurityService._merge_warnings(
        warnings
    )

    assert len(result) == 2

    assert result[-1].code == (
        "SECURITY_REPORT_WARNINGS_TRUNCATED"
    )


def test_context_error_propagates():

    import pytest

    service, context_service, orchestrator = (
        make_service()
    )

    context_service.build_context.side_effect = (
        RuntimeError("Synthetic retrieval failure")
    )

    with pytest.raises(RuntimeError):

        service.analyze_repository(
            "https://github.com/example/project"
        )

    orchestrator.analyze.assert_not_called()