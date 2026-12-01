from app.rules.quality.duplication_rule import (
    CodeDuplicationRule
)

from app.rules.repository_rule import (
    RepositoryRuleContext
)

from app.schemas.finding import (
    FindingType,
    FindingSeverity
)

from test_duplication_metrics import (
    BLOCK,
    make_files
)


def make_context(sources):

    return RepositoryRuleContext(
        parsed_files=make_files(sources)
    )


def test_rule_metadata():

    rule = CodeDuplicationRule()

    assert rule.metadata.rule_id == "CQ-007"


def test_duplicate_finding():

    result = CodeDuplicationRule().analyze(
        make_context({
            "a.py": BLOCK,
            "b.py": BLOCK
        })
    )

    assert len(result.findings) == 1

    assert result.findings[0].rule_id == "CQ-007"


def test_related_locations():

    result = CodeDuplicationRule().analyze(
        make_context({
            "a.py": BLOCK,
            "b.py": BLOCK,
            "c.py": BLOCK
        })
    )

    finding = result.findings[0]

    assert finding.location.file_path == "a.py"

    assert len(finding.related_locations) == 2

    assert {
        location.file_path
        for location in finding.related_locations
    } == {"b.py", "c.py"}


def test_finding_type_and_severity():

    result = CodeDuplicationRule().analyze(
        make_context({
            "a.py": BLOCK,
            "b.py": BLOCK
        })
    )

    finding = result.findings[0]

    assert finding.finding_type == (
        FindingType.DUPLICATION
    )

    assert finding.severity == (
        FindingSeverity.MEDIUM
    )


def test_no_duplicate_finding():

    result = CodeDuplicationRule().analyze(
        make_context({
            "a.py": BLOCK
        })
    )

    assert result.findings == []


def test_finding_serialization():

    result = CodeDuplicationRule().analyze(
        make_context({
            "a.py": BLOCK,
            "b.py": BLOCK
        })
    )

    data = result.findings[0].model_dump(
        mode="json"
    )

    assert data["related_locations"][0][
        "file_path"
    ] == "b.py"


def test_deterministic_fingerprint():

    context = make_context({
        "a.py": BLOCK,
        "b.py": BLOCK
    })

    rule = CodeDuplicationRule()

    first = rule.analyze(context)

    second = rule.analyze(context)

    assert first.findings[0].fingerprint == (
        second.findings[0].fingerprint
    )


def test_truncation_propagation(monkeypatch):

    monkeypatch.setattr(
        "app.metrics.duplication."
        "MAX_DUPLICATION_WINDOWS",
        1
    )

    result = CodeDuplicationRule().analyze(
        make_context({
            "a.py": BLOCK,
            "b.py": BLOCK
        })
    )

    assert result.truncated