from types import SimpleNamespace

import pytest

from app.integrations.osv.client import OSVPackage

from app.integrations.osv.normalizer import (
    DependencyVersionResolver,
    OSVFindingNormalizer
)

from app.schemas.finding import (
    FindingSeverity,
    FindingType
)

from app.schemas.security import (
    SecurityScannerType
)


def make_dependency(
    ecosystem="PyPI",
    name="requests",
    version="==2.19.0",
    direct=False
):

    return SimpleNamespace(
        ecosystem=SimpleNamespace(
            value=ecosystem
        ),

        name=name,

        version_constraint=version,

        is_direct_reference=direct,

        manifest_path="requirements.txt"
    )


def make_advisory():

    return {
        "id": "TEST-2026-001",

        "aliases": [
            "CVE-2026-12345"
        ],

        "database_specific": {
            "severity": "HIGH"
        },

        "affected": [
            {
                "package": {
                    "name": "requests",
                    "ecosystem": "PyPI"
                },

                "ranges": [
                    {
                        "type": "ECOSYSTEM",

                        "events": [
                            {"introduced": "0"},

                            {"fixed": "2.20.0"}
                        ]
                    }
                ]
            }
        ]
    }


def make_package():

    return OSVPackage(
        name="requests",
        ecosystem="PyPI",
        version="2.19.0"
    )


@pytest.mark.parametrize(
    "ecosystem, name, version, expected",
    [
        (
            "PyPI",
            "requests",
            "==2.19.0",
            "2.19.0"
        ),
        (
            "PyPI",
            "Django",
            "==3.2.0",
            "3.2.0"
        ),
        (
            "npm",
            "lodash",
            "4.17.20",
            "4.17.20"
        ),
        (
            "Maven",
            "org.example:library",
            "2.14.1",
            "2.14.1"
        )
    ]
)
def test_exact_versions(
    ecosystem,
    name,
    version,
    expected
):

    package = DependencyVersionResolver.resolve(
        make_dependency(
            ecosystem=ecosystem,
            name=name,
            version=version
        )
    )

    assert package.version == expected


@pytest.mark.parametrize(
    "version",
    [
        ">=2.19.0",
        "~=2.19.0",
        "==2.*",
        "",
        "*",
        "latest"
    ]
)
def test_unresolved_versions(version):

    assert DependencyVersionResolver.resolve(
        make_dependency(version=version)
    ) is None


def test_npm_version_range():

    assert DependencyVersionResolver.resolve(
        make_dependency(
            ecosystem="npm",
            name="lodash",
            version="^4.17.20"
        )
    ) is None


def test_direct_reference():

    assert DependencyVersionResolver.resolve(
        make_dependency(direct=True)
    ) is None


def test_package_name_normalization():

    package = DependencyVersionResolver.resolve(
        make_dependency(
            name="My_Package"
        )
    )

    assert package.name == "my-package"


def test_finding_normalization():

    finding, details = (
        OSVFindingNormalizer().normalize(
            make_advisory(),

            make_package(),

            "requirements.txt"
        )
    )

    assert finding.rule_id.startswith("DEP-")

    assert finding.finding_type == (
        FindingType.VULNERABLE_DEPENDENCY
    )

    assert finding.severity == (
        FindingSeverity.HIGH
    )

    assert finding.security.scanner == (
        SecurityScannerType.OSV
    )

    assert details.package_name == "requests"

    assert details.fixed_versions == ["2.20.0"]


def test_references():

    references = (
        OSVFindingNormalizer.get_references(
            make_advisory()
        )
    )

    assert {
        reference.identifier

        for reference in references
    } == {
        "TEST-2026-001",
        "CVE-2026-12345"
    }


def test_unknown_severity():

    advisory = make_advisory()

    advisory.pop("database_specific")

    assert (
        OSVFindingNormalizer.get_severity(
            advisory
        )
        == FindingSeverity.INFO
    )


def test_withdrawn_advisory():

    advisory = make_advisory()

    advisory["withdrawn"] = (
        "2026-01-01T00:00:00Z"
    )

    assert OSVFindingNormalizer().normalize(
        advisory,

        make_package(),

        "requirements.txt"
    ) is None


def test_deterministic_fingerprint():

    normalizer = OSVFindingNormalizer()

    first, _ = normalizer.normalize(
        make_advisory(),

        make_package(),

        "requirements.txt"
    )

    second, _ = normalizer.normalize(
        make_advisory(),

        make_package(),

        "requirements.txt"
    )

    assert first.fingerprint == second.fingerprint


def test_raw_advisory_text_excluded():

    advisory = make_advisory()

    advisory["details"] = (
        "Synthetic private advisory content"
    )

    finding, _ = (
        OSVFindingNormalizer().normalize(
            advisory,

            make_package(),

            "requirements.txt"
        )
    )

    assert (
        "Synthetic private advisory content"
        not in finding.model_dump_json()
    )