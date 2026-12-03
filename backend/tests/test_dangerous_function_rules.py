import pytest

from app.parsers.python_parser import PythonASTParser

from app.rules.base import RuleContext

from app.rules.engine import RuleEngine

from app.rules.security.default_registry import (
    create_default_security_registry
)

from app.rules.security.dangerous_function_rules import (
    UnsafeEvalRule,
    UnsafeExecRule,
    DynamicCompileRule,
    UnsafeDynamicImportRule
)

from app.schemas.finding import (
    FindingCategory,
    FindingSeverity
)

from app.schemas.security import (
    SecurityFinding,
    SecurityScannerType
)


def analyze(rule, source):

    parsed = PythonASTParser().parse(
        "main.py",
        source
    )

    return rule.analyze(
        RuleContext(parsed_file=parsed)
    )

@pytest.mark.parametrize(
    "rule, source, expected_id, severity",
    [
        (
            UnsafeEvalRule(),
            "eval(expression)",
            "SEC-008",
            FindingSeverity.HIGH
        ),

        (
            UnsafeEvalRule(),
            'eval("1 + 2")',
            "SEC-008",
            FindingSeverity.LOW
        ),

        (
            UnsafeEvalRule(),
            "import builtins as b\nb.eval(expression)",
            "SEC-008",
            FindingSeverity.HIGH
        ),

        (
            UnsafeEvalRule(),
            "from builtins import eval as run\nrun(expression)",
            "SEC-008",
            FindingSeverity.HIGH
        ),

        (
            UnsafeExecRule(),
            "exec(code)",
            "SEC-009",
            FindingSeverity.HIGH
        ),

        (
            UnsafeExecRule(),
            'exec("value = 1")',
            "SEC-009",
            FindingSeverity.LOW
        ),

        (
            DynamicCompileRule(),
            "compile(source, 'file', 'exec')",
            "SEC-010",
            FindingSeverity.MEDIUM
        ),

        (
            UnsafeDynamicImportRule(),
            "__import__(module_name)",
            "SEC-011",
            FindingSeverity.MEDIUM
        ),

        (
            UnsafeDynamicImportRule(),
            "import importlib\nimportlib.import_module(name)",
            "SEC-011",
            FindingSeverity.MEDIUM
        ),

        (
            UnsafeDynamicImportRule(),
            "from importlib import import_module as load\nload(name)",
            "SEC-011",
            FindingSeverity.MEDIUM
        )
    ]
)
def test_dangerous_function_detection(
    rule,
    source,
    expected_id,
    severity
):

    findings = analyze(
        rule,
        source
    )

    assert len(findings) == 1

    finding = findings[0]

    assert finding.rule_id == expected_id

    assert finding.severity == severity

    assert finding.category == (
        FindingCategory.SECURITY
    )

    assert isinstance(
        finding,
        SecurityFinding
    )

@pytest.mark.parametrize(
    "rule, source",
    [
        (
            UnsafeEvalRule(),
            "import ast\nast.literal_eval(value)"
        ),

        (
            UnsafeEvalRule(),
            "calculator.eval(value)"
        ),

        (
            UnsafeEvalRule(),
            "def eval(value):\n    return value\neval(value)"
        ),

        (
            UnsafeEvalRule(),
            "eval()"
        ),

        (
            UnsafeExecRule(),
            "executor.exec(value)"
        ),

        (
            DynamicCompileRule(),
            'compile("1 + 2", "file", "eval")'
        ),

        (
            UnsafeDynamicImportRule(),
            '__import__("math")'
        ),

        (
            UnsafeDynamicImportRule(),
            'import importlib\nimportlib.import_module("math")'
        ),

        (
            UnsafeDynamicImportRule(),
            "loader.import_module(value)"
        )
    ]
)
def test_ignored_calls(
    rule,
    source
):

    assert analyze(
        rule,
        source
    ) == []

def test_security_metadata():

    finding = analyze(
        UnsafeEvalRule(),

        "eval(expression)"
    )[0]

    assert finding.security.scanner == (
        SecurityScannerType.CUSTOM_AST
    )

    assert finding.security.references[
        0
    ].identifier == "CWE-95"

    assert finding.security.cvss_score is None


def test_dynamic_import_cwe():

    finding = analyze(
        UnsafeDynamicImportRule(),

        "__import__(name)"
    )[0]

    assert finding.security.references[
        0
    ].identifier == "CWE-470"


def test_argument_not_serialized():

    value = "synthetic-sensitive-value"

    finding = analyze(
        UnsafeEvalRule(),

        f'eval("{value}")'
    )[0]

    assert value not in finding.model_dump_json()


def test_finding_location():

    finding = analyze(
        UnsafeEvalRule(),

        "value = 1\nresult = eval(expression)"
    )[0]

    assert finding.location.file_path == "main.py"

    assert finding.location.start_line == 2

    assert finding.location.symbol == "builtins.eval"


def test_deterministic_fingerprint():

    first = analyze(
        UnsafeEvalRule(),

        "eval(expression)"
    )[0]

    second = analyze(
        UnsafeEvalRule(),

        "eval(expression)"
    )[0]

    assert first.fingerprint == second.fingerprint

def test_security_registry():

    registry = create_default_security_registry()

    identifiers = {
        rule.metadata.rule_id

        for rule in registry.get_all_rules()
    }

    assert registry.total_rules == 17

    assert {
        "SEC-008",
        "SEC-009",
        "SEC-010",
        "SEC-011"
    }.issubset(identifiers)


def test_all_dangerous_function_rules():

    source = (
        "import importlib\n"
        "eval(expression)\n"
        "exec(code)\n"
        "compile(source, 'file', 'exec')\n"
        "importlib.import_module(name)\n"
    )

    parsed = PythonASTParser().parse(
        "main.py",
        source
    )

    registry = create_default_security_registry()

    result = RuleEngine(registry).execute({
        parsed.path: parsed
    })

    assert len(result.findings) == 4

    assert {
        finding.rule_id

        for finding in result.findings
    } == {
        "SEC-008",
        "SEC-009",
        "SEC-010",
        "SEC-011"
    }

    assert all(
        isinstance(finding, SecurityFinding)

        for finding in result.findings
    )


def test_clean_source():

    parsed = PythonASTParser().parse(
        "main.py",

        "def add(a, b):\n"
        "    return a + b\n"
    )

    registry = create_default_security_registry()

    result = RuleEngine(registry).execute({
        parsed.path: parsed
    })

    assert result.findings == []

