from app.analyzers.quality.finding_collector import (
    FindingCollector,
    CollectionStatus
)

from app.schemas.finding import (
    Finding,
    FindingLocation,
    FindingSeverity,
    FindingConfidence,
    FindingCategory,
    FindingType
)


MODULE = (
    "app.analyzers.quality.finding_collector"
)


def make_finding(
    rule_id="CQ-001",
    path="main.py",
    line=1,
    severity=FindingSeverity.LOW
):

    return Finding(
        rule_id=rule_id,
        title="Sample finding",
        description="Example quality issue",
        category=FindingCategory.CODE_QUALITY,
        finding_type=FindingType.CODE_SMELL,
        severity=severity,
        confidence=FindingConfidence.HIGH,
        location=FindingLocation(
            file_path=path,
            start_line=line
        ),
        recommendation="Improve the code"
    )


def test_add_finding():

    collector = FindingCollector()

    status = collector.add(
        make_finding()
    )

    assert status == CollectionStatus.ACCEPTED

    assert collector.total_findings == 1


def test_duplicate_finding():

    collector = FindingCollector()

    collector.add(make_finding())

    status = collector.add(make_finding())

    assert status == CollectionStatus.DUPLICATE

    assert collector.total_findings == 1

    assert collector.duplicate_count == 1


def test_different_locations():

    collector = FindingCollector()

    collector.add(make_finding(line=1))

    collector.add(make_finding(line=2))

    assert collector.total_findings == 2


def test_severity_sorting():

    collector = FindingCollector()

    collector.add(
        make_finding(
            line=1,
            severity=FindingSeverity.LOW
        )
    )

    collector.add(
        make_finding(
            line=2,
            severity=FindingSeverity.HIGH
        )
    )

    findings = collector.get_findings()

    assert findings[0].severity == FindingSeverity.HIGH


def test_file_limit(monkeypatch):

    monkeypatch.setattr(
        f"{MODULE}.MAX_FINDINGS_PER_FILE",
        1
    )

    collector = FindingCollector()

    collector.add(make_finding(line=1))

    status = collector.add(
        make_finding(line=2)
    )

    assert status == CollectionStatus.LIMIT_REACHED

    assert collector.truncated


def test_rule_limit(monkeypatch):

    monkeypatch.setattr(
        f"{MODULE}.MAX_FINDINGS_PER_RULE",
        1
    )

    collector = FindingCollector()

    collector.add(make_finding(path="a.py"))

    status = collector.add(
        make_finding(path="b.py")
    )

    assert status == CollectionStatus.LIMIT_REACHED


def test_global_limit(monkeypatch):

    monkeypatch.setattr(
        f"{MODULE}.MAX_TOTAL_FINDINGS",
        1
    )

    collector = FindingCollector()

    collector.add(make_finding())

    status = collector.add(
        make_finding(
            rule_id="CQ-002",
            path="other.py"
        )
    )

    assert status == CollectionStatus.LIMIT_REACHED

    assert collector.total_findings == 1


def test_rejected_count(monkeypatch):

    monkeypatch.setattr(
        f"{MODULE}.MAX_TOTAL_FINDINGS",
        0
    )

    collector = FindingCollector()

    collector.add(make_finding())

    assert collector.rejected_count == 1


def test_deterministic_location_sorting():

    collector = FindingCollector()

    collector.add(make_finding(line=20))

    collector.add(make_finding(line=5))

    findings = collector.get_findings()

    assert findings[0].location.start_line == 5


def test_duplicate_does_not_mark_truncated():

    collector = FindingCollector()

    collector.add(make_finding())

    collector.add(make_finding())

    assert not collector.truncated