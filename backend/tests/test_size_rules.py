import pytest

from app.parsers.python_parser import (
    PythonASTParser
)

from app.rules.base import RuleContext

from app.rules.engine import RuleEngine

from app.rules.quality.size_rules import (
    FunctionLengthRule,
    FunctionParameterRule,
    ClassLengthRule,
    ClassMethodCountRule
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
        "app/service.py",
        source
    )

    return RuleContext(
        parsed_file=parsed
    )


def function_source(lines):

    return "\n".join(
        ["def process():"]
        + ["    pass"] * (lines - 1)
    )


def parameter_source(count):

    parameters = ", ".join(
        f"arg_{index}"
        for index in range(count)
    )

    return (
        f"def process({parameters}): pass"
    )


def class_source(lines):

    return "\n".join(
        ["class Service:"]
        + ["    pass"] * (lines - 1)
    )


def method_source(count):

    return "\n".join(
        ["class Service:"]
        + [
            f"    def method_{index}(self): pass"
            for index in range(count)
        ]
    )

@pytest.mark.parametrize(
    "rule_class, source_factory, threshold",
    [
        (
            FunctionLengthRule,
            function_source,
            50
        ),
        (
            FunctionParameterRule,
            parameter_source,
            5
        ),
        (
            ClassLengthRule,
            class_source,
            300
        ),
        (
            ClassMethodCountRule,
            method_source,
            20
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
            FunctionLengthRule,
            function_source,
            50
        ),
        (
            FunctionParameterRule,
            parameter_source,
            5
        ),
        (
            ClassLengthRule,
            class_source,
            300
        ),
        (
            ClassMethodCountRule,
            method_source,
            20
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

    findings = rule_class().analyze(context)

    assert len(findings) == 1

    assert findings[0].severity == (
        FindingSeverity.LOW
    )

    assert findings[0].evidence[0].observed_value == (
        threshold + 1
    )

    assert findings[0].evidence[0].threshold_value == (
        threshold
    )


@pytest.mark.parametrize(
    "rule_class, source_factory, threshold",
    [
        (
            FunctionLengthRule,
            function_source,
            50
        ),
        (
            FunctionParameterRule,
            parameter_source,
            5
        ),
        (
            ClassLengthRule,
            class_source,
            300
        ),
        (
            ClassMethodCountRule,
            method_source,
            20
        )
    ]
)
def test_medium_severity(
    rule_class,
    source_factory,
    threshold
):

    context = make_context(
        source_factory(threshold * 2 + 1)
    )

    findings = rule_class().analyze(context)

    assert findings[0].severity == (
        FindingSeverity.MEDIUM
    )


@pytest.mark.parametrize(
    "rule_class",
    [
        FunctionLengthRule,
        FunctionParameterRule,
        ClassLengthRule,
        ClassMethodCountRule
    ]
)
def test_invalid_threshold(rule_class):

    with pytest.raises(ValueError):

        rule_class(threshold=0)

def test_function_length_metadata():

    assert FunctionLengthRule().metadata.rule_id == (
        "CQ-003"
    )


def test_function_parameter_metadata():

    assert FunctionParameterRule().metadata.rule_id == (
        "CQ-004"
    )


def test_class_length_metadata():

    assert ClassLengthRule().metadata.rule_id == (
        "CQ-005"
    )


def test_class_method_metadata():

    assert ClassMethodCountRule().metadata.rule_id == (
        "CQ-006"
    )


def test_method_receiver_excluded():

    context = make_context("""
class Service:
    def process(self, a, b, c, d, e):
        pass
""")

    findings = FunctionParameterRule().analyze(
        context
    )

    assert findings == []


def test_static_method_parameters_counted():

    context = make_context("""
class Service:
    @staticmethod
    def process(self, a, b, c, d, e):
        pass
""")

    findings = FunctionParameterRule().analyze(
        context
    )

    assert len(findings) == 1

    assert findings[0].evidence[0].observed_value == 6


def test_custom_threshold():

    context = make_context(
        function_source(10)
    )

    rule = FunctionLengthRule(
        threshold=5
    )

    assert len(rule.analyze(context)) == 1


def test_finding_location():

    context = make_context(
        function_source(51)
    )

    finding = FunctionLengthRule().analyze(
        context
    )[0]

    assert finding.location.file_path == (
        "app/service.py"
    )

    assert finding.location.start_line == 1

    assert finding.location.end_line == 51

    assert finding.location.symbol == "process"

    assert finding.finding_type == (
        FindingType.MAINTAINABILITY
    )


def test_deterministic_fingerprint():

    context = make_context(
        function_source(51)
    )

    rule = FunctionLengthRule()

    first = rule.analyze(context)[0]

    second = rule.analyze(context)[0]

    assert first.fingerprint == second.fingerprint


def test_nested_class_finding():

    context = make_context("""
class Outer:
    class Inner:
        def first(self):
            pass

        def second(self):
            pass
""")

    rule = ClassMethodCountRule(
        threshold=1
    )

    findings = rule.analyze(context)

    assert len(findings) == 1

    assert findings[0].location.symbol == (
        "Outer.Inner"
    )


def test_no_functions_or_classes():

    context = make_context("x = 1")

    for rule in [
        FunctionLengthRule(),
        FunctionParameterRule(),
        ClassLengthRule(),
        ClassMethodCountRule()
    ]:

        assert rule.analyze(context) == []

def test_all_production_rules_registered():

    registry = create_default_quality_registry()

    rule_ids = {
        rule.metadata.rule_id
        for rule in registry.get_all_rules()
    }

    assert {
        "CQ-001",
        "CQ-002",
        "CQ-003",
        "CQ-004",
        "CQ-005",
        "CQ-006"
    } <= rule_ids


def test_size_rules_engine_integration():

    source = "\n\n".join([
        function_source(51),
        parameter_source(6),
        class_source(301),
        method_source(21)
    ])

    context = make_context(source)

    engine = RuleEngine(
        create_default_quality_registry(),
        RuleConfiguration(
            enabled_rules={
                "CQ-001",
                "CQ-002",
                "CQ-003",
                "CQ-004",
                "CQ-005",
                "CQ-006"
            }
        )
    )

    result = engine.execute({
        context.parsed_file.path:
            context.parsed_file
    })

    assert {
        finding.rule_id
        for finding in result.findings
    } == {
        "CQ-003",
        "CQ-004",
        "CQ-005",
        "CQ-006"
    }

    assert len(result.rule_results) >= 6

    assert len(result.findings) == 4

