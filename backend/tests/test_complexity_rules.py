import pytest

from app.parsers.python_parser import (
    PythonASTParser
)

from app.rules.base import RuleContext

from app.rules.engine import RuleEngine

from app.rules.quality.complexity_rules import (
    CyclomaticComplexityRule,
    CognitiveComplexityRule
)

from app.rules.quality.default_registry import (
    create_default_quality_registry
)

from app.schemas.finding import (
    FindingSeverity,
    FindingType
)

from app.schemas.rule_config import (
    RuleConfiguration
)

def make_context(source):

    parsed = PythonASTParser().parse(
        "app/main.py",
        source
    )

    return RuleContext(
        parsed_file=parsed
    )


def flat_source(count):

    lines = ["def process():"]

    for index in range(count):

        lines.append(
            f"    if condition_{index}:"
        )

        lines.append("        pass")

    return "\n".join(lines)


def nested_source(count):

    lines = ["def process():"]

    for index in range(count):

        indent = "    " * (index + 1)

        lines.append(
            f"{indent}if condition_{index}:"
        )

    lines.append(
        "    " * (count + 1) + "pass"
    )

    return "\n".join(lines)

def test_cyclomatic_rule_metadata():

    rule = CyclomaticComplexityRule()

    assert rule.metadata.rule_id == "CQ-001"


def test_simple_function_no_finding():

    context = make_context(
        "def process(): return 1"
    )

    findings = CyclomaticComplexityRule().analyze(
        context
    )

    assert findings == []


def test_cyclomatic_threshold_boundary():

    context = make_context(
        flat_source(9)
    )

    findings = CyclomaticComplexityRule().analyze(
        context
    )

    assert findings == []


def test_cyclomatic_threshold_exceeded():

    context = make_context(
        flat_source(10)
    )

    findings = CyclomaticComplexityRule().analyze(
        context
    )

    assert len(findings) == 1

    assert findings[0].rule_id == "CQ-001"

    assert findings[0].evidence[0].observed_value == 11


def test_cyclomatic_high_severity():

    context = make_context(
        flat_source(20)
    )

    findings = CyclomaticComplexityRule().analyze(
        context
    )

    assert findings[0].severity == (
        FindingSeverity.HIGH
    )


def test_custom_cyclomatic_threshold():

    context = make_context(
        flat_source(3)
    )

    rule = CyclomaticComplexityRule(
        threshold=2
    )

    findings = rule.analyze(context)

    assert len(findings) == 1


def test_invalid_cyclomatic_threshold():

    with pytest.raises(ValueError):

        CyclomaticComplexityRule(
            threshold=0
        )

def test_cognitive_rule_metadata():

    rule = CognitiveComplexityRule()

    assert rule.metadata.rule_id == "CQ-002"


def test_cognitive_simple_function():

    context = make_context(
        "def process(): return 1"
    )

    findings = CognitiveComplexityRule().analyze(
        context
    )

    assert findings == []


def test_cognitive_threshold_boundary():

    context = make_context(
        nested_source(5)
    )

    findings = CognitiveComplexityRule().analyze(
        context
    )

    assert findings == []


def test_cognitive_threshold_exceeded():

    context = make_context(
        nested_source(6)
    )

    findings = CognitiveComplexityRule().analyze(
        context
    )

    assert len(findings) == 1

    assert findings[0].evidence[0].observed_value == 21


def test_cognitive_high_severity():

    context = make_context(
        nested_source(8)
    )

    findings = CognitiveComplexityRule().analyze(
        context
    )

    assert findings[0].severity == (
        FindingSeverity.HIGH
    )


def test_custom_cognitive_threshold():

    context = make_context(
        nested_source(3)
    )

    rule = CognitiveComplexityRule(
        threshold=3
    )

    assert len(rule.analyze(context)) == 1


def test_invalid_cognitive_threshold():

    with pytest.raises(ValueError):

        CognitiveComplexityRule(
            threshold=0
        )

def test_finding_location():

    context = make_context(
        flat_source(10)
    )

    finding = CyclomaticComplexityRule().analyze(
        context
    )[0]

    assert finding.location.file_path == (
        "app/main.py"
    )

    assert finding.location.start_line == 1

    assert finding.location.symbol == "process"

    assert finding.finding_type == (
        FindingType.COMPLEXITY
    )


def test_deterministic_fingerprint():

    context = make_context(
        flat_source(10)
    )

    rule = CyclomaticComplexityRule()

    first = rule.analyze(context)[0]

    second = rule.analyze(context)[0]

    assert first.fingerprint == second.fingerprint


def test_default_registry():

    registry = create_default_quality_registry()

    rule_ids = {
        rule.metadata.rule_id
        for rule in registry.get_all_rules()
        }

    assert { "CQ-001", "CQ-002" } <= rule_ids


def test_production_rule_engine():

    context = make_context(
        nested_source(12)
    )

    engine = RuleEngine(
        create_default_quality_registry(),
        RuleConfiguration(
            enabled_rules={
                "CQ-001",
                "CQ-002"
            }
        )
    )

    result = engine.execute({
        context.parsed_file.path:
            context.parsed_file
    })

    assert len(result.findings) == 2

    assert {
        finding.rule_id
        for finding in result.findings
    } == {
        "CQ-001",
        "CQ-002"
    }


def test_nested_function_independent_finding():

    inner = nested_source(6)

    source = (
        "def outer():\n"
        + "\n".join(
            "    " + line
            for line in inner.splitlines()
        )
    )

    context = make_context(source)

    findings = CognitiveComplexityRule().analyze(
        context
    )

    assert len(findings) == 1

    assert findings[0].location.symbol == (
        "outer.process"
    )


def test_async_function_finding():

    source = flat_source(10).replace(
        "def process",
        "async def process",
        1
    )

    context = make_context(source)

    findings = CyclomaticComplexityRule().analyze(
        context
    )

    assert len(findings) == 1