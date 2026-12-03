import pytest

from app.parsers.python_parser import PythonASTParser

from app.rules.base import RuleContext

from app.rules.engine import RuleEngine

from app.rules.security.default_registry import (
    create_default_security_registry
)

from app.rules.security.command_injection_rules import (
    UnsafeOSSystemRule,
    SubprocessShellRule,
    DynamicShellCommandRule,
    UnsafeOSPopenRule
)

from app.schemas.finding import (
    FindingSeverity,
    FindingConfidence,
    FindingCategory
)


def analyze(rule, source):

    parsed = PythonASTParser().parse(
        "commands.py",
        source
    )

    return rule.analyze(
        RuleContext(parsed_file=parsed)
    )

@pytest.mark.parametrize(
    "rule, source, expected_id, severity",
    [
        (
            UnsafeOSSystemRule(),
            "import os\nos.system(command)",
            "SEC-016",
            FindingSeverity.HIGH
        ),
        (
            UnsafeOSSystemRule(),
            'import os\nos.system("git status")',
            "SEC-016",
            FindingSeverity.LOW
        ),
        (
            SubprocessShellRule(),
            "import subprocess\n"
            'subprocess.run("git status", shell=True)',
            "SEC-017",
            FindingSeverity.MEDIUM
        ),
        (
            SubprocessShellRule(),
            "import subprocess\n"
            "subprocess.run(command, shell=flag)",
            "SEC-017",
            FindingSeverity.MEDIUM
        ),
        (
            DynamicShellCommandRule(),
            "import subprocess\n"
            "subprocess.run(command, shell=True)",
            "SEC-018",
            FindingSeverity.HIGH
        ),
        (
            DynamicShellCommandRule(),
            "import subprocess\n"
            'subprocess.run(f"echo {value}", shell=True)',
            "SEC-018",
            FindingSeverity.HIGH
        ),
        (
            DynamicShellCommandRule(),
            "import subprocess\n"
            'command = "echo " + value\n'
            "subprocess.run(command, shell=True)",
            "SEC-018",
            FindingSeverity.HIGH
        ),
        (
            DynamicShellCommandRule(),
            "import subprocess\n"
            "subprocess.getoutput(command)",
            "SEC-018",
            FindingSeverity.HIGH
        ),
        (
            UnsafeOSPopenRule(),
            "import os\nos.popen(command)",
            "SEC-019",
            FindingSeverity.HIGH
        ),
        (
            UnsafeOSPopenRule(),
            'import os\nos.popen("git status")',
            "SEC-019",
            FindingSeverity.LOW
        )
    ]
)
def test_command_detection(
    rule,
    source,
    expected_id,
    severity
):

    findings = analyze(rule, source)

    assert len(findings) == 1

    finding = findings[0]

    assert finding.rule_id == expected_id

    assert finding.severity == severity

    assert finding.category == (
        FindingCategory.SECURITY
    )

    assert finding.security.references[
        0
    ].identifier == "CWE-78"

@pytest.mark.parametrize(
    "source",
    [
        (
            "import subprocess\n"
            'subprocess.run(["git", "status"])'
        ),
        (
            "import subprocess\n"
            'subprocess.run(["echo", value], shell=False)'
        ),
        (
            "import subprocess\n"
            'subprocess.Popen(["git", "status"], shell=False)'
        ),
        (
            "import subprocess\n"
            "subprocess.run(command, shell=False)"
        ),
        "worker.run(command)",
        "custom_object.system(command)",
        'print("git status")'
    ]
)
def test_no_command_injection_findings(source):

    rules = [
        UnsafeOSSystemRule(),
        SubprocessShellRule(),
        DynamicShellCommandRule(),
        UnsafeOSPopenRule()
    ]

    for rule in rules:

        assert analyze(rule, source) == []

def test_unknown_shell_confidence():

    finding = analyze(
        SubprocessShellRule(),
        "import subprocess\n"
        "subprocess.run(command, shell=flag)"
    )[0]

    assert finding.confidence == (
        FindingConfidence.LOW
    )


def test_command_value_not_serialized():

    finding = analyze(
        UnsafeOSSystemRule(),
        "import os\n"
        'os.system("synthetic-private-command")'
    )[0]

    assert (
        "synthetic-private-command"
        not in finding.model_dump_json()
    )


def test_finding_location():

    finding = analyze(
        UnsafeOSSystemRule(),
        "import os\n"
        "os.system(command)"
    )[0]

    assert finding.location.file_path == "commands.py"

    assert finding.location.start_line == 2

    assert finding.location.symbol == "os.system"


def test_deterministic_fingerprint():

    source = (
        "import os\n"
        "os.system(command)"
    )

    first = analyze(
        UnsafeOSSystemRule(),
        source
    )[0]

    second = analyze(
        UnsafeOSSystemRule(),
        source
    )[0]

    assert first.fingerprint == second.fingerprint

def test_registry_integration():

    registry = create_default_security_registry()

    assert registry.total_rules == 17

    parsed = PythonASTParser().parse(
        "commands.py",

        "import os\n"
        "import subprocess\n"
        "os.system(command)\n"
        'subprocess.run("git status", shell=True)\n'
        "subprocess.run(command, shell=True)\n"
        "os.popen(command)\n"
    )

    result = RuleEngine(registry).execute({
        parsed.path: parsed
    })

    assert len(result.findings) == 4

    assert {
        finding.rule_id

        for finding in result.findings
    } == {
        "SEC-016",
        "SEC-017",
        "SEC-018",
        "SEC-019"
    }


@pytest.mark.parametrize(
    "source, expected_id",
    [
        (
            "import subprocess\n"
            'subprocess.run("git status", shell=True)',
            "SEC-017"
        ),
        (
            "import subprocess\n"
            "subprocess.run(command, shell=True)",
            "SEC-018"
        ),
        (
            "import subprocess\n"
            "subprocess.run(command, shell=flag)",
            "SEC-017"
        )
    ]
)
def test_mutually_exclusive_rules(source, expected_id):

    parsed = PythonASTParser().parse(
        "commands.py",
        source
    )

    registry = create_default_security_registry()

    result = RuleEngine(registry).execute({
        parsed.path: parsed
    })

    assert len(result.findings) == 1

    assert result.findings[0].rule_id == expected_id