import pytest

from app.parsers.python_parser import (
    PythonASTParser
)

from app.rules.base import RuleContext

from app.rules.engine import RuleEngine

from app.schemas.rule_config import (
    RuleConfiguration
)

from app.rules.quality.exception_rules import (
    BareExceptRule,
    BroadExceptionRule,
    SilentExceptionRule
)

from app.rules.quality.default_registry import (
    create_default_quality_registry
)

from app.schemas.finding import (
    FindingSeverity,
    FindingConfidence,
    FindingType
)


def make_context(source):

    return RuleContext(
        parsed_file=PythonASTParser().parse(
            "app/service.py",
            source
        )
    )


def make_source(exception, body="pass"):

    return (
        "try:\n"
        "    work()\n"
        f"except{exception}:\n"
        f"    {body}\n"
    )

def test_bare_except_metadata():

    assert BareExceptRule().metadata.rule_id == (
        "CQ-013"
    )


def test_bare_except_finding():

    context = make_context(
        make_source("", "recover()")
    )

    findings = BareExceptRule().analyze(context)

    assert len(findings) == 1

    assert findings[0].severity == (
        FindingSeverity.MEDIUM
    )

    assert findings[0].confidence == (
        FindingConfidence.HIGH
    )

    assert findings[0].finding_type == (
        FindingType.ERROR_HANDLING
    )


def test_typed_except_not_bare():

    context = make_context(
        make_source(" Exception")
    )

    assert BareExceptRule().analyze(context) == []


def test_bare_direct_reraise_exempt():

    context = make_context(
        make_source("", "raise")
    )

    assert BareExceptRule().analyze(context) == []

def test_broad_exception_metadata():

    assert BroadExceptionRule().metadata.rule_id == (
        "CQ-014"
    )


def test_broad_exception_finding():

    context = make_context(
        make_source(
            " Exception",
            "recover()"
        )
    )

    findings = BroadExceptionRule().analyze(
        context
    )

    assert len(findings) == 1

    assert findings[0].severity == (
        FindingSeverity.LOW
    )

    assert findings[0].confidence == (
        FindingConfidence.MEDIUM
    )


def test_base_exception_severity():

    context = make_context(
        make_source(
            " BaseException",
            "recover()"
        )
    )

    finding = BroadExceptionRule().analyze(
        context
    )[0]

    assert finding.severity == (
        FindingSeverity.MEDIUM
    )


def test_broad_exception_tuple():

    context = make_context(
        make_source(
            " (ValueError, Exception)"
        )
    )

    assert len(
        BroadExceptionRule().analyze(context)
    ) == 1


def test_specific_exception_no_finding():

    context = make_context(
        make_source(" ValueError")
    )

    assert BroadExceptionRule().analyze(
        context
    ) == []


def test_bare_except_not_broad_finding():

    context = make_context(
        make_source("")
    )

    assert BroadExceptionRule().analyze(
        context
    ) == []


def test_broad_direct_reraise_exempt():

    context = make_context(
        make_source(" Exception", "raise")
    )

    assert BroadExceptionRule().analyze(
        context
    ) == []

def test_silent_exception_metadata():

    assert SilentExceptionRule().metadata.rule_id == (
        "CQ-015"
    )


@pytest.mark.parametrize(
    "body",
    [
        "pass",
        "...",
        "'ignored'"
    ]
)
def test_silent_exception_finding(body):

    context = make_context(
        make_source(" ValueError", body)
    )

    findings = SilentExceptionRule().analyze(
        context
    )

    assert len(findings) == 1

    assert findings[0].severity == (
        FindingSeverity.MEDIUM
    )

    assert findings[0].confidence == (
        FindingConfidence.HIGH
    )


def test_logging_not_silent():

    context = make_context(
        make_source(
            " ValueError",
            "logger.exception('failed')"
        )
    )

    assert SilentExceptionRule().analyze(
        context
    ) == []


def test_reraise_not_silent():

    context = make_context(
        make_source(
            " ValueError",
            "raise"
        )
    )

    assert SilentExceptionRule().analyze(
        context
    ) == []


def test_finding_location():

    context = make_context(
        make_source(" ValueError")
    )

    finding = SilentExceptionRule().analyze(
        context
    )[0]

    assert finding.location.start_line == 3

    assert finding.location.end_line == 4


def test_deterministic_fingerprint():

    context = make_context(
        make_source(" ValueError")
    )

    rule = SilentExceptionRule()

    first = rule.analyze(context)[0]

    second = rule.analyze(context)[0]

    assert first.fingerprint == second.fingerprint

def execute(source):

    context = make_context(source)

    registry = create_default_quality_registry()

    configuration = RuleConfiguration(
        enabled_rules={
            "CQ-013",
            "CQ-014",
            "CQ-015"
        }
    )

    return RuleEngine(
        registry,
        configuration
    ).execute({
        context.parsed_file.path:
            context.parsed_file
    })


def test_default_registry():

    registry = create_default_quality_registry()

    assert registry.total_rules >= 15

    assert isinstance(
        registry.get_rule("CQ-013"),
        BareExceptRule
    )

    assert isinstance(
        registry.get_rule("CQ-014"),
        BroadExceptionRule
    )

    assert isinstance(
        registry.get_rule("CQ-015"),
        SilentExceptionRule
    )


def test_multiple_findings_same_handler():

    result = execute(
        make_source("")
    )

    assert {
        finding.rule_id
        for finding in result.findings
    } == {
        "CQ-013",
        "CQ-015"
    }

    assert len(result.findings) == 2

    assert len({
        finding.fingerprint
        for finding in result.findings
    }) == 2


def test_broad_silent_handler():

    result = execute(
        make_source(" Exception")
    )

    assert {
        finding.rule_id
        for finding in result.findings
    } == {
        "CQ-014",
        "CQ-015"
    }


def test_engine_integration():

    source = "\n\n".join([
        make_source("", "recover()"),

        make_source(
            " Exception",
            "recover()"
        ),

        make_source(" ValueError")
    ])

    result = execute(source)

    assert {
        finding.rule_id
        for finding in result.findings
    } == {
        "CQ-013",
        "CQ-014",
        "CQ-015"
    }

    assert len(result.findings) == 3


def test_safe_exception_handling():

    result = execute(
        make_source(
            " ValueError",
            "raise"
        )
    )

    assert result.findings == []


def test_empty_module():

    result = execute("x = 1")

    assert result.findings == []

