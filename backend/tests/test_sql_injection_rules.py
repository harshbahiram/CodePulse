import pytest

from app.parsers.python_parser import PythonASTParser

from app.rules.base import RuleContext

from app.rules.engine import RuleEngine

from app.rules.security.default_registry import (
    create_default_security_registry
)

from app.rules.security.sql_injection_rules import (
    SQLFStringRule,
    SQLConcatenationRule,
    SQLFormattingRule,
    DynamicSQLExecutionRule
)

from app.schemas.finding import (
    FindingSeverity,
    FindingConfidence
)


def analyze(rule, source):

    parsed = PythonASTParser().parse(
        "database.py",
        source
    )

    return rule.analyze(
        RuleContext(parsed_file=parsed)
    )


@pytest.mark.parametrize(
    "rule, source, expected_id",
    [
        (
            SQLFStringRule(),
            'cursor.execute(f"SELECT {value}")',
            "SEC-012"
        ),
        (
            SQLFStringRule(),
            'query = f"SELECT {value}"\n'
            'cursor.execute(query)',
            "SEC-012"
        ),
        (
            SQLConcatenationRule(),
            'cursor.execute("SELECT " + value)',
            "SEC-013"
        ),
        (
            SQLFormattingRule(),
            'cursor.execute("SELECT {}".format(value))',
            "SEC-014"
        ),
        (
            SQLFormattingRule(),
            'cursor.execute("SELECT %s" % value)',
            "SEC-014"
        ),
        (
            DynamicSQLExecutionRule(),
            'cursor.execute(query)',
            "SEC-015"
        ),
        (
            SQLFStringRule(),
            'from sqlalchemy import text\n'
            'session.execute(text(f"SELECT {value}"))',
            "SEC-012"
        )
    ]
)
def test_sql_detection(rule, source, expected_id):

    findings = analyze(rule, source)

    assert len(findings) == 1

    assert findings[0].rule_id == expected_id

    assert findings[0].security.references[
        0
    ].identifier == "CWE-89"


@pytest.mark.parametrize(
    "source",
    [
        'cursor.execute("SELECT 1")',

        'cursor.execute("SELECT ?", (value,))',

        'cursor.execute("SELECT %s", (value,))',

        'query = "SELECT ?"\n'
        'cursor.execute(query, (value,))',

        'worker.execute(task)',

        'print(f"SELECT {value}")'
    ]
)
def test_no_sql_findings(source):

    rules = [
        SQLFStringRule(),
        SQLConcatenationRule(),
        SQLFormattingRule(),
        DynamicSQLExecutionRule()
    ]

    for rule in rules:

        assert analyze(rule, source) == []


def test_parameters_do_not_hide_interpolation():

    findings = analyze(
        SQLFStringRule(),
        'cursor.execute(f"SELECT {value}", params)'
    )

    assert len(findings) == 1


def test_dynamic_query_confidence():

    finding = analyze(
        DynamicSQLExecutionRule(),
        "cursor.execute(query)"
    )[0]

    assert finding.severity == (
        FindingSeverity.MEDIUM
    )

    assert finding.confidence == (
        FindingConfidence.LOW
    )


def test_sql_source_not_serialized():

    finding = analyze(
        SQLFStringRule(),
        'cursor.execute(f"SELECT synthetic_private_value {value}")'
    )[0]

    assert (
        "synthetic_private_value"
        not in finding.model_dump_json()
    )


def test_finding_location():

    finding = analyze(
        SQLFStringRule(),
        'query = f"SELECT {value}"\n'
        'cursor.execute(query)'
    )[0]

    assert finding.location.start_line == 2

    assert finding.location.symbol == "execute"


def test_deterministic_fingerprint():

    source = 'cursor.execute(f"SELECT {value}")'

    first = analyze(SQLFStringRule(), source)[0]

    second = analyze(SQLFStringRule(), source)[0]

    assert first.fingerprint == second.fingerprint


def test_registry_integration():

    registry = create_default_security_registry()

    assert registry.total_rules == 12

    parsed = PythonASTParser().parse(
        "database.py",
        'cursor.execute(f"SELECT {value}")\n'
        'cursor.execute("SELECT " + value)\n'
        'cursor.execute("SELECT {}".format(value))\n'
        'cursor.execute(query)'
    )

    result = RuleEngine(registry).execute({
        parsed.path: parsed
    })

    assert {
        finding.rule_id
        for finding in result.findings
    } == {
        "SEC-012",
        "SEC-013",
        "SEC-014",
        "SEC-015"
    }

    assert len(result.findings) == 4


def test_single_execution_single_finding():

    registry = create_default_security_registry()

    parsed = PythonASTParser().parse(
        "database.py",
        'cursor.execute(f"SELECT {value}")'
    )

    result = RuleEngine(registry).execute({
        parsed.path: parsed
    })

    assert len(result.findings) == 1