import pytest

from pydantic import ValidationError

from app.schemas.finding import (
    Finding,
    FindingLocation,
    FindingEvidence,
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence
)


def make_finding(**overrides):

    data = {
        "rule_id": "CQ-001",
        "title": "Complex function",
        "description": "Function complexity is high",
        "category": FindingCategory.CODE_QUALITY,
        "finding_type": FindingType.COMPLEXITY,
        "severity": FindingSeverity.MEDIUM,
        "confidence": FindingConfidence.HIGH,
        "location": FindingLocation(
            file_path="app/main.py",
            start_line=10,
            end_line=30,
            symbol="process"
        ),
        "recommendation": "Simplify the function"
    }

    data.update(overrides)

    return Finding(**data)


def test_valid_finding():

    finding = make_finding()

    assert finding.rule_id == "CQ-001"

    assert finding.severity == FindingSeverity.MEDIUM


def test_fingerprint_generated():

    finding = make_finding()

    assert len(finding.fingerprint) == 64

    assert int(finding.fingerprint, 16) >= 0


def test_deterministic_fingerprint():

    first = make_finding()

    second = make_finding()

    assert first.fingerprint == second.fingerprint


def test_different_rule_fingerprint():

    first = make_finding()

    second = make_finding(
        rule_id="CQ-002"
    )

    assert first.fingerprint != second.fingerprint


def test_different_location_fingerprint():

    first = make_finding()

    second = make_finding(
        location=FindingLocation(
            file_path="app/utils.py",
            start_line=10
        )
    )

    assert first.fingerprint != second.fingerprint


def test_description_does_not_change_identity():

    first = make_finding()

    second = make_finding(
        description="Updated description"
    )

    assert first.fingerprint == second.fingerprint


def test_supplied_fingerprint_is_recomputed():

    finding = make_finding(
        fingerprint="invalid"
    )

    assert finding.fingerprint != "invalid"

    assert len(finding.fingerprint) == 64


@pytest.mark.parametrize(
    "rule_id",
    [
        "",
        "cq-001",
        "CQ001",
        "CQ-1",
        "001"
    ]
)
def test_invalid_rule_id(rule_id):

    with pytest.raises(ValidationError):

        make_finding(rule_id=rule_id)


@pytest.mark.parametrize(
    "path",
    [
        "../main.py",
        "/app/main.py",
        "app/../main.py",
        "app\\main.py",
        "C:/main.py",
        "app//main.py",
        "app/./main.py"
    ]
)
def test_invalid_file_path(path):

    with pytest.raises(ValidationError):

        FindingLocation(
            file_path=path,
            start_line=1
        )


def test_invalid_start_line():

    with pytest.raises(ValidationError):

        FindingLocation(
            file_path="main.py",
            start_line=0
        )


def test_invalid_end_line():

    with pytest.raises(ValidationError):

        FindingLocation(
            file_path="main.py",
            start_line=20,
            end_line=10
        )


def test_invalid_column_range():

    with pytest.raises(ValidationError):

        FindingLocation(
            file_path="main.py",
            start_line=1,
            end_line=1,
            start_column=10,
            end_column=5
        )


def test_multiline_column_range():

    location = FindingLocation(
        file_path="main.py",
        start_line=1,
        end_line=2,
        start_column=10,
        end_column=5
    )

    assert location.end_line == 2


def test_finding_evidence():

    evidence = FindingEvidence(
        description="Complexity exceeded",
        metric_name="complexity",
        observed_value=18,
        threshold_value=10
    )

    finding = make_finding(
        evidence=[evidence]
    )

    assert finding.evidence[0].observed_value == 18


def test_finding_serialization():

    finding = make_finding()

    data = finding.model_dump(mode="json")

    assert data["severity"] == "medium"

    assert data["category"] == "code_quality"


def test_invalid_severity():

    with pytest.raises(ValidationError):

        make_finding(severity="unknown")


def test_invalid_confidence():

    with pytest.raises(ValidationError):

        make_finding(confidence="unknown")