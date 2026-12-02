from app.parsers.python_parser import (
    PythonASTParser
)

from app.rules.base import RuleContext

from app.rules.engine import RuleEngine

from app.rules.quality.unused_import_rule import (
    UnusedImportRule
)

from app.rules.quality.dead_code_rule import (
    DeadCodeRule
)

from app.rules.quality.default_registry import (
    create_default_quality_registry
)

from app.schemas.finding import (
    FindingSeverity,
    FindingType,
    FindingConfidence
)


def make_context(source):

    return RuleContext(
        parsed_file=PythonASTParser().parse(
            "app/main.py",
            source
        )
    )


def test_unused_import_metadata():

    assert UnusedImportRule().metadata.rule_id == (
        "CQ-008"
    )


def test_dead_code_metadata():

    assert DeadCodeRule().metadata.rule_id == (
        "CQ-009"
    )


def test_unused_import_finding():

    context = make_context("import os")

    findings = UnusedImportRule().analyze(
        context
    )

    assert len(findings) == 1

    assert findings[0].location.symbol == "os"

    assert findings[0].finding_type == (
        FindingType.UNUSED_IMPORT
    )

    assert findings[0].severity == (
        FindingSeverity.LOW
    )

    assert findings[0].confidence == (
        FindingConfidence.MEDIUM
    )


def test_used_import_no_finding():

    context = make_context(
        "import os\nos.getcwd()"
    )

    assert UnusedImportRule().analyze(
        context
    ) == []


def test_multiple_unused_imports():

    context = make_context(
        "import os, json"
    )

    findings = UnusedImportRule().analyze(
        context
    )

    assert len(findings) == 2

    assert (
        findings[0].fingerprint
        != findings[1].fingerprint
    )


def test_dead_code_finding():

    context = make_context("""
def process():
    return True
    print("unreachable")
""")

    findings = DeadCodeRule().analyze(
        context
    )

    assert len(findings) == 1

    assert findings[0].finding_type == (
        FindingType.DEAD_CODE
    )

    assert findings[0].severity == (
        FindingSeverity.MEDIUM
    )

    assert findings[0].confidence == (
        FindingConfidence.HIGH
    )


def test_reachable_code_no_finding():

    context = make_context("""
def process():
    x = 1
    return x
""")

    assert DeadCodeRule().analyze(
        context
    ) == []


def test_dead_code_grouping():

    context = make_context("""
def process():
    return True
    x = 1
    y = 2
""")

    findings = DeadCodeRule().analyze(
        context
    )

    assert len(findings) == 1

    assert findings[0].evidence[0].observed_value == 2


def test_deterministic_fingerprint():

    context = make_context("import os")

    rule = UnusedImportRule()

    first = rule.analyze(context)[0]

    second = rule.analyze(context)[0]

    assert first.fingerprint == second.fingerprint


def test_default_registry():

    registry = create_default_quality_registry()

    assert registry.total_rules >= 9

    assert isinstance(
        registry.get_rule("CQ-008"),
        UnusedImportRule
    )

    assert isinstance(
        registry.get_rule("CQ-009"),
        DeadCodeRule
    )


def test_production_engine_integration():

    context = make_context("""
import os
import json

def process():
    data = json.loads("{}")
    return data
    print("unreachable")
""")

    registry = create_default_quality_registry()

    result = RuleEngine(registry).execute({
        context.parsed_file.path:
            context.parsed_file
    })

    assert {
        finding.rule_id
        for finding in result.findings
    } == {
        "CQ-008",
        "CQ-009"
    }

    assert len(result.findings) == 2

    assert len(result.rule_results) == (
        registry.total_rules
    )