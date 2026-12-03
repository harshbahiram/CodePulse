import pytest

from app.parsers.python_parser import PythonASTParser

from app.rules.base import RuleContext

from app.rules.engine import RuleEngine

from app.rules.security.default_registry import (
    create_default_security_registry
)

from app.rules.security.configuration_rules import (
    UnsafePickleRule,
    UnsafeYAMLRule,
    DisabledSSLVerificationRule,
    InsecureDebugModeRule,
    UnsafeXMLParsingRule,
    InsecureTemporaryFileRule
)

from app.schemas.finding import (
    FindingSeverity,
    FindingCategory
)


def analyze(rule, source):

    parsed = PythonASTParser().parse(
        "configuration.py",
        source
    )

    return rule.analyze(
        RuleContext(parsed_file=parsed)
    )


@pytest.mark.parametrize(
    "rule, source, rule_id, severity, cwe",
    [
        (
            UnsafePickleRule(),
            "import pickle\npickle.loads(data)",
            "SEC-025",
            FindingSeverity.HIGH,
            "CWE-502"
        ),
        (
            UnsafeYAMLRule(),
            "import yaml\nyaml.unsafe_load(data)",
            "SEC-026",
            FindingSeverity.HIGH,
            "CWE-502"
        ),
        (
            DisabledSSLVerificationRule(),
            "import requests\n"
            "requests.get(url, verify=False)",
            "SEC-027",
            FindingSeverity.HIGH,
            "CWE-295"
        ),
        (
            InsecureDebugModeRule(),
            "from fastapi import FastAPI\n"
            "FastAPI(debug=True)",
            "SEC-028",
            FindingSeverity.MEDIUM,
            "CWE-489"
        ),
        (
            UnsafeXMLParsingRule(),
            "from lxml import etree\n"
            "etree.XMLParser(resolve_entities=True)",
            "SEC-029",
            FindingSeverity.MEDIUM,
            "CWE-611"
        ),
        (
            InsecureTemporaryFileRule(),
            "import tempfile\ntempfile.mktemp()",
            "SEC-030",
            FindingSeverity.MEDIUM,
            "CWE-377"
        )
    ]
)
def test_configuration_rule(
    rule,
    source,
    rule_id,
    severity,
    cwe
):

    findings = analyze(rule, source)

    assert len(findings) == 1

    finding = findings[0]

    assert finding.rule_id == rule_id

    assert finding.severity == severity

    assert finding.category == (
        FindingCategory.SECURITY
    )

    assert (
        finding.security.references[0].identifier
        == cwe
    )

    assert finding.recommendation


@pytest.mark.parametrize(
    "source",
    [
        "import json\njson.loads(data)",

        "import yaml\nyaml.safe_load(data)",

        "import requests\n"
        "requests.get(url, verify=True)",

        "from fastapi import FastAPI\n"
        "FastAPI(debug=False)",

        "from lxml import etree\n"
        "etree.XMLParser(resolve_entities=False)",

        "import tempfile\ntempfile.mkstemp()"
    ]
)
def test_no_configuration_findings(source):

    rules = [
        UnsafePickleRule(),
        UnsafeYAMLRule(),
        DisabledSSLVerificationRule(),
        InsecureDebugModeRule(),
        UnsafeXMLParsingRule(),
        InsecureTemporaryFileRule()
    ]

    for rule in rules:

        assert analyze(rule, source) == []


def test_sensitive_data_not_serialized():

    finding = analyze(
        UnsafePickleRule(),

        "import pickle\n"
        'pickle.loads(b"synthetic-private-data")'
    )[0]

    assert (
        "synthetic-private-data"
        not in finding.model_dump_json()
    )


def test_finding_location():

    finding = analyze(
        UnsafePickleRule(),

        "import pickle\npickle.loads(data)"
    )[0]

    assert finding.location.file_path == (
        "configuration.py"
    )

    assert finding.location.start_line == 2

    assert finding.location.symbol == "pickle.loads"


def test_deterministic_fingerprint():

    source = (
        "import pickle\npickle.loads(data)"
    )

    first = analyze(
        UnsafePickleRule(),
        source
    )[0]

    second = analyze(
        UnsafePickleRule(),
        source
    )[0]

    assert first.fingerprint == second.fingerprint


def test_registry_integration():

    registry = create_default_security_registry()

    assert registry.total_rules == 23

    source = """
import pickle
import yaml
import requests
import tempfile

from fastapi import FastAPI
from lxml import etree

pickle.loads(data)
yaml.unsafe_load(data)
requests.get(url, verify=False)
FastAPI(debug=True)
etree.XMLParser(resolve_entities=True)
tempfile.mktemp()
"""

    parsed = PythonASTParser().parse(
        "configuration.py",
        source
    )

    result = RuleEngine(registry).execute({
        parsed.path: parsed
    })

    assert len(result.findings) == 6

    assert {
        finding.rule_id

        for finding in result.findings
    } == {
        "SEC-025",
        "SEC-026",
        "SEC-027",
        "SEC-028",
        "SEC-029",
        "SEC-030"
    }


def test_unique_registered_rule_ids():

    registry = create_default_security_registry()

    rule_ids = [
        rule.metadata.rule_id

        for rule in registry.get_all_rules()
    ]

    assert len(rule_ids) == 23

    assert len(set(rule_ids)) == 23

    assert set(rule_ids) == {
        f"SEC-{number:03d}"

        for number in range(8, 31)
    }