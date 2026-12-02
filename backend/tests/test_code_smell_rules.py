import pytest

from app.parsers.python_parser import (
    PythonASTParser
)

from app.rules.base import RuleContext

from app.rules.engine import RuleEngine

from app.schemas.rule_config import (
    RuleConfiguration
)

from app.rules.quality.code_smell_rules import (
    ExcessiveNestingRule,
    MutableDefaultArgumentRule,
    ExcessiveReturnRule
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

    parsed = PythonASTParser().parse(
        "app/service.py",
        source
    )

    return RuleContext(
        parsed_file=parsed
    )


def nested_source(depth):

    lines = ["def process():"]

    for index in range(depth):

        lines.append(
            "    " * (index + 1)
            + f"if condition_{index}:"
        )

    lines.append(
        "    " * (depth + 1)
        + "pass"
    )

    return "\n".join(lines)


def return_source(count):

    lines = ["def process(value):"]

    for index in range(count - 1):

        lines.extend([
            f"    if value == {index}:",
            f"        return {index}"
        ])

    lines.append("    return None")

    return "\n".join(lines)

@pytest.mark.parametrize(
    "rule_class, source_factory, threshold",
    [
        (
            ExcessiveNestingRule,
            nested_source,
            4
        ),
        (
            ExcessiveReturnRule,
            return_source,
            5
        )
    ]
)
def test_threshold_boundary(
    rule_class,
    source_factory,
    threshold
):

    context = make_context(
        source_factory(threshold)
    )

    assert rule_class().analyze(context) == []


@pytest.mark.parametrize(
    "rule_class, source_factory, threshold",
    [
        (
            ExcessiveNestingRule,
            nested_source,
            4
        ),
        (
            ExcessiveReturnRule,
            return_source,
            5
        )
    ]
)
def test_threshold_exceeded(
    rule_class,
    source_factory,
    threshold
):

    context = make_context(
        source_factory(threshold + 1)
    )

    findings = rule_class().analyze(
        context
    )

    assert len(findings) == 1

    assert findings[0].evidence[0].observed_value == (
        threshold + 1
    )

    assert findings[0].evidence[0].threshold_value == (
        threshold
    )


@pytest.mark.parametrize(
    "rule_class",
    [
        ExcessiveNestingRule,
        ExcessiveReturnRule
    ]
)
@pytest.mark.parametrize(
    "threshold",
    [0, -1, True, 2.5]
)
def test_invalid_threshold(
    rule_class,
    threshold
):

    with pytest.raises(ValueError):

        rule_class(threshold=threshold)


def test_custom_threshold():

    context = make_context(
        nested_source(3)
    )

    rule = ExcessiveNestingRule(
        threshold=2
    )

    assert len(rule.analyze(context)) == 1


def test_nesting_severity():

    context = make_context(
        nested_source(5)
    )

    finding = ExcessiveNestingRule().analyze(
        context
    )[0]

    assert finding.severity == (
        FindingSeverity.MEDIUM
    )


def test_return_severity():

    context = make_context(
        return_source(6)
    )

    finding = ExcessiveReturnRule().analyze(
        context
    )[0]

    assert finding.severity == (
        FindingSeverity.LOW
    )

def test_mutable_default_finding():

    context = make_context(
        "def process(items=[]): pass"
    )

    findings = (
        MutableDefaultArgumentRule()
        .analyze(context)
    )

    assert len(findings) == 1

    finding = findings[0]

    assert finding.rule_id == "CQ-011"

    assert finding.location.symbol == (
        "process.items"
    )

    assert finding.finding_type == (
        FindingType.POTENTIAL_BUG
    )

    assert finding.severity == (
        FindingSeverity.MEDIUM
    )

    assert finding.confidence == (
        FindingConfidence.HIGH
    )


def test_constructor_confidence():

    context = make_context(
        "def process(items=list()): pass"
    )

    finding = (
        MutableDefaultArgumentRule()
        .analyze(context)[0]
    )

    assert finding.confidence == (
        FindingConfidence.MEDIUM
    )


def test_safe_default():

    context = make_context(
        "def process(items=None): pass"
    )

    assert (
        MutableDefaultArgumentRule()
        .analyze(context)
    ) == []


def test_multiple_mutable_defaults():

    context = make_context(
        "def process(items=[], config={}): pass"
    )

    findings = (
        MutableDefaultArgumentRule()
        .analyze(context)
    )

    assert len(findings) == 2

    assert len({
        finding.fingerprint
        for finding in findings
    }) == 2


def test_nested_function():

    context = make_context("""
def outer():
    def inner(items=[]):
        pass
    return inner
""")

    findings = (
        MutableDefaultArgumentRule()
        .analyze(context)
    )

    assert len(findings) == 1

    assert findings[0].location.symbol == (
        "outer.inner.items"
    )


def test_deterministic_fingerprint():

    context = make_context(
        "def process(items=[]): pass"
    )

    rule = MutableDefaultArgumentRule()

    first = rule.analyze(context)[0]

    second = rule.analyze(context)[0]

    assert first.fingerprint == second.fingerprint

