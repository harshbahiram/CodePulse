import pytest

from app.integrations.bandit.normalizer import (
    BanditFindingNormalizer
)

from app.schemas.finding import (
    FindingSeverity,
    FindingConfidence,
    FindingType
)

from app.schemas.security import (
    SecurityScannerType
)


def make_issue(**overrides):

    issue = {
        "test_id": "B307",

        "filename": "sources/source_00001.py",

        "line_number": 5,

        "col_offset": 4,

        "issue_severity": "MEDIUM",

        "issue_confidence": "HIGH",

        "issue_cwe": {
            "id": 78
        },

        "code": "synthetic-private-source",

        "issue_text": "synthetic-private-value"
    }

    issue.update(overrides)

    return issue


def normalize(**overrides):

    return BanditFindingNormalizer().normalize(
        make_issue(**overrides),

        {
            "source_00001.py": "app/main.py"
        }
    )


def test_rule_identifier():

    finding = normalize()

    assert finding.rule_id == "BANDIT-307"

    assert finding.security.scanner_rule_id == "B307"

    assert finding.security.scanner == (
        SecurityScannerType.BANDIT
    )


def test_path_mapping():

    finding = normalize()

    assert finding.location.file_path == "app/main.py"

    assert finding.location.start_line == 5

    assert finding.location.start_column == 4


def test_windows_path_mapping():

    finding = normalize(
        filename=r"C:\temp\sources\source_00001.py"
    )

    assert finding.location.file_path == "app/main.py"


@pytest.mark.parametrize(
    "value, expected",
    [
        ("HIGH", FindingSeverity.HIGH),

        ("MEDIUM", FindingSeverity.MEDIUM),

        ("LOW", FindingSeverity.LOW),

        ("UNDEFINED", FindingSeverity.INFO)
    ]
)
def test_severity_mapping(value, expected):

    finding = normalize(
        issue_severity=value
    )

    assert finding.severity == expected


def test_confidence_mapping():

    finding = normalize()

    assert finding.confidence == (
        FindingConfidence.HIGH
    )


def test_cwe_mapping():

    finding = normalize()

    assert (
        finding.security.references[0].identifier
        == "CWE-78"
    )


def test_finding_type():

    finding = normalize(
        test_id="B608"
    )

    assert finding.finding_type == (
        FindingType.SQL_INJECTION
    )


def test_sensitive_data_excluded():

    serialized = normalize().model_dump_json()

    assert "synthetic-private-source" not in serialized

    assert "synthetic-private-value" not in serialized

    assert "source_00001.py" not in serialized


@pytest.mark.parametrize(
    "overrides",
    [
        {"test_id": "invalid"},

        {"line_number": 0},

        {"line_number": "5"},

        {"filename": "unknown.py"}
    ]
)
def test_invalid_finding(overrides):

    assert normalize(**overrides) is None


def test_deterministic_fingerprint():

    assert (
        normalize().fingerprint
        == normalize().fingerprint
    )