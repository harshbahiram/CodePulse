import pytest

from app.parsers.python_parser import PythonASTParser

from app.rules.base import RuleContext

from app.rules.engine import RuleEngine

from app.rules.security.default_registry import (
    create_default_security_registry
)

from app.rules.security.crypto_rules import (
    WeakMD5Rule,
    WeakSHA1Rule,
    InsecureRandomnessRule,
    WeakEncryptionAlgorithmRule,
    InsecureECBModeRule
)

from app.schemas.finding import (
    FindingSeverity,
    FindingCategory,
    FindingConfidence
)


def analyze(rule, source):

    parsed = PythonASTParser().parse(
        "crypto.py",
        source
    )

    return rule.analyze(
        RuleContext(parsed_file=parsed)
    )

@pytest.mark.parametrize(
    "rule, source, rule_id, severity, cwe",
    [
        (
            WeakMD5Rule(),
            "import hashlib\nhashlib.md5(data)",
            "SEC-020",
            FindingSeverity.MEDIUM,
            "CWE-328"
        ),
        (
            WeakSHA1Rule(),
            "import hashlib\nhashlib.sha1(data)",
            "SEC-021",
            FindingSeverity.MEDIUM,
            "CWE-328"
        ),
        (
            InsecureRandomnessRule(),
            "import random\n"
            "otp = random.randint(100000, 999999)",
            "SEC-022",
            FindingSeverity.MEDIUM,
            "CWE-338"
        ),
        (
            WeakEncryptionAlgorithmRule(),
            "from Crypto.Cipher import DES\n"
            "DES.new(key)",
            "SEC-023",
            FindingSeverity.HIGH,
            "CWE-327"
        ),
        (
            InsecureECBModeRule(),
            "from Crypto.Cipher import AES\n"
            "AES.new(key, AES.MODE_ECB)",
            "SEC-024",
            FindingSeverity.HIGH,
            "CWE-327"
        )
    ]
)
def test_crypto_rule_detection(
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
        "import hashlib\nhashlib.sha256(data)",

        "import hashlib\n"
        "hashlib.md5(data, usedforsecurity=False)",

        "import secrets\n"
        "token = secrets.token_urlsafe(32)",

        "import random\n"
        "dice = random.randint(1, 6)",

        "from Crypto.Cipher import AES\n"
        "AES.new(key, AES.MODE_GCM)"
    ]
)
def test_no_crypto_findings(source):

    rules = [
        WeakMD5Rule(),
        WeakSHA1Rule(),
        InsecureRandomnessRule(),
        WeakEncryptionAlgorithmRule(),
        InsecureECBModeRule()
    ]

    for rule in rules:

        assert analyze(rule, source) == []

def test_sensitive_value_not_serialized():

    finding = analyze(
        WeakMD5Rule(),
        "import hashlib\n"
        'hashlib.md5(b"synthetic-private-value")'
    )[0]

    assert (
        "synthetic-private-value"
        not in finding.model_dump_json()
    )


def test_finding_location():

    finding = analyze(
        WeakMD5Rule(),
        "import hashlib\n"
        "hashlib.md5(data)"
    )[0]

    assert finding.location.file_path == "crypto.py"

    assert finding.location.start_line == 2

    assert finding.location.symbol == "hashlib.md5"


def test_deterministic_fingerprint():

    source = (
        "import hashlib\n"
        "hashlib.md5(data)"
    )

    first = analyze(
        WeakMD5Rule(),
        source
    )[0]

    second = analyze(
        WeakMD5Rule(),
        source
    )[0]

    assert first.fingerprint == second.fingerprint


def test_randomness_confidence():

    finding = analyze(
        InsecureRandomnessRule(),
        "import random\n"
        "token = random.getrandbits(128)"
    )[0]

    assert finding.confidence == (
        FindingConfidence.MEDIUM
    )

def test_registry_integration():

    registry = create_default_security_registry()

    assert registry.total_rules == 23

    source = """
        import hashlib
        import random

        from Crypto.Cipher import DES, AES

        hashlib.md5(data)
        hashlib.sha1(data)

        otp = random.randint(100000, 999999)

        DES.new(key)
        AES.new(key, AES.MODE_ECB)
    """

    parsed = PythonASTParser().parse(
        "crypto.py",
        source
    )

    result = RuleEngine(registry).execute({
        parsed.path: parsed
    })

    assert len(result.findings) == 5

    assert {
        finding.rule_id

        for finding in result.findings
    } == {
        "SEC-020",
        "SEC-021",
        "SEC-022",
        "SEC-023",
        "SEC-024"
    }


def test_single_operation_single_finding():

    registry = create_default_security_registry()

    parsed = PythonASTParser().parse(
        "crypto.py",
        "import hashlib\nhashlib.md5(data)"
    )

    result = RuleEngine(registry).execute({
        parsed.path: parsed
    })

    assert len(result.findings) == 1

    assert result.findings[0].rule_id == "SEC-020"

