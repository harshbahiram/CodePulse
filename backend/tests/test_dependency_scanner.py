from types import SimpleNamespace
from unittest.mock import MagicMock

from app.integrations.osv.client import OSVPackage

from app.integrations.osv.exceptions import (
    OSVTimeoutError
)

from app.scanners.security.dependency_scanner import (
    DependencySecurityScanner
)

from app.schemas.intelligence import AnalysisStatus

from test_code_quality_analyzer import make_context

from test_osv_normalizer import (
    make_dependency,
    make_advisory
)


def make_dependency_result(
    dependencies,
    status=AnalysisStatus.SUCCESS
):

    return SimpleNamespace(
        status=status,
        dependencies=dependencies
    )


def make_package():

    return OSVPackage(
        name="requests",
        ecosystem="PyPI",
        version="2.19.0"
    )


def make_client_factory(
    vulnerable=True
):

    client = MagicMock()

    client.__enter__.return_value = client

    client.query_batch.return_value = {
        make_package(): (
            ["TEST-2026-001"]
            if vulnerable
            else []
        )
    }

    client.get_vulnerability.return_value = (
        make_advisory()
    )

    factory = MagicMock(
        return_value=client
    )

    return factory, client


def test_vulnerable_dependency():

    context = make_context({
        "requirements.txt": "requests==2.19.0"
    })

    factory, client = make_client_factory()

    scanner = DependencySecurityScanner(
        client_factory=factory
    )

    result = scanner.analyze(
        context,

        dependency_result=make_dependency_result([
            make_dependency()
        ])
    )

    assert result.status == AnalysisStatus.SUCCESS

    assert result.statistics.scanned_dependencies == 1

    assert (
        result.statistics.vulnerable_dependencies
        == 1
    )

    assert len(result.findings) == 1

    assert (
        result.vulnerabilities[0].package_name
        == "requests"
    )

    client.get_vulnerability.assert_called_once()


def test_clean_dependency():

    context = make_context({
        "requirements.txt": "requests==2.19.0"
    })

    factory, _ = make_client_factory(
        vulnerable=False
    )

    result = DependencySecurityScanner(
        client_factory=factory
    ).analyze(
        context,

        dependency_result=make_dependency_result([
            make_dependency()
        ])
    )

    assert result.status == AnalysisStatus.SUCCESS

    assert result.findings == []


def test_unresolved_dependency():

    context = make_context({
        "requirements.txt": "requests>=2.19.0"
    })

    factory, _ = make_client_factory()

    result = DependencySecurityScanner(
        client_factory=factory
    ).analyze(
        context,

        dependency_result=make_dependency_result([
            make_dependency(
                version=">=2.19.0"
            )
        ])
    )

    assert result.status == AnalysisStatus.SKIPPED

    assert result.statistics.skipped_dependencies == 1

    factory.assert_not_called()


def test_partial_coverage():

    context = make_context({
        "requirements.txt": (
            "requests==2.19.0\n"
            "django>=4.0"
        )
    })

    factory, _ = make_client_factory()

    result = DependencySecurityScanner(
        client_factory=factory
    ).analyze(
        context,

        dependency_result=make_dependency_result([
            make_dependency(),

            make_dependency(
                name="django",
                version=">=4.0"
            )
        ])
    )

    assert result.status == AnalysisStatus.PARTIAL

    assert result.statistics.scanned_dependencies == 1

    assert result.statistics.skipped_dependencies == 1


def test_osv_timeout():

    context = make_context({
        "requirements.txt": "requests==2.19.0"
    })

    factory, client = make_client_factory()

    client.query_batch.side_effect = OSVTimeoutError(
        "Synthetic timeout"
    )

    result = DependencySecurityScanner(
        client_factory=factory
    ).analyze(
        context,

        dependency_result=make_dependency_result([
            make_dependency()
        ])
    )

    assert result.status == AnalysisStatus.FAILED

    assert result.statistics.failed_dependencies == 1

    assert result.findings == []


def test_advisory_retrieval_failure():

    context = make_context({
        "requirements.txt": "requests==2.19.0"
    })

    factory, client = make_client_factory()

    client.get_vulnerability.side_effect = (
        OSVTimeoutError("Synthetic timeout")
    )

    result = DependencySecurityScanner(
        client_factory=factory
    ).analyze(
        context,

        dependency_result=make_dependency_result([
            make_dependency()
        ])
    )

    assert result.status == AnalysisStatus.FAILED

    assert result.statistics.failed_dependencies == 1


def test_duplicate_package_queries():

    context = make_context({
        "requirements.txt": "requests==2.19.0"
    })

    factory, client = make_client_factory()

    result = DependencySecurityScanner(
        client_factory=factory
    ).analyze(
        context,

        dependency_result=make_dependency_result([
            make_dependency(),
            make_dependency()
        ])
    )

    client.query_batch.assert_called_once_with([
        make_package()
    ])

    assert result.statistics.unique_packages_queried == 1

    assert len(result.findings) == 1


def test_no_dependencies():

    context = make_context({
        "main.py": "print('hello')"
    })

    factory, _ = make_client_factory()

    result = DependencySecurityScanner(
        client_factory=factory
    ).analyze(
        context,

        dependency_result=make_dependency_result([])
    )

    assert result.status == AnalysisStatus.SKIPPED

    factory.assert_not_called()


def test_existing_dependency_analyzer_integration():

    context = make_context({
        "requirements.txt": "requests==2.19.0"
    })

    factory, _ = make_client_factory()

    result = DependencySecurityScanner(
        client_factory=factory
    ).analyze(context)

    assert result.statistics.scanned_dependencies == 1

    assert len(result.findings) == 1