import pytest

from app.scanners.security.secret_scanner import (
    SecretScanner
)

from app.schemas.security import (
    SecurityScannerType
)

from app.schemas.intelligence import AnalysisStatus

from test_code_quality_analyzer import make_context

@pytest.mark.parametrize(
    "name, expected",
    [
        ("password", "SEC-001"),

        ("db_password", "SEC-001"),

        ("adminPassword", "SEC-001"),

        ("API_KEY", "SEC-002"),

        ("apiKey", "SEC-002"),

        ("jwt_secret", "SEC-007"),

        ("access_token", "SEC-007"),

        ("password_hash", None),

        ("token_expiry", None),

        ("username", None)
    ]
)
def test_classify_name(name, expected):

    assert SecretScanner.classify_name(
        name
    ) == expected

@pytest.mark.parametrize(
    "value",
    [
        "",

        "your_api_key",

        "changeme",

        "replace_me",

        "${API_KEY}",

        "{{ password }}",

        "<YOUR_SECRET>",

        "********",

        "[REDACTED]"
    ]
)
def test_placeholders(value):

    assert SecretScanner.is_placeholder(value)

@pytest.mark.parametrize(
    "source, expected_rule",
    [
        (
            'password = "synthetic-pass-123"',

            "SEC-001"
        ),

        (
            'API_KEY = "synthetic-key-12345"',

            "SEC-002"
        ),

        (
            'jwt_secret = "aB7xQ9mK2pL5"',

            "SEC-007"
        ),

        (
            'db_url = "postgresql://user:synthetic-pass@localhost/db"',

            "SEC-006"
        ),

        (
            'key = "-----BEGIN PRIVATE KEY-----"',

            "SEC-005"
        )
    ]
)
def test_secret_detection(source, expected_rule):

    findings, incomplete = SecretScanner().scan_file(
        "config.py",

        source
    )

    assert not incomplete

    assert any(
        finding.rule_id == expected_rule

        for finding in findings
    )

@pytest.mark.parametrize(
    "source",
    [
        'password = os.getenv("DB_PASSWORD")',

        'api_key = "your_api_key"',

        'token = "${TOKEN}"',

        'password = "changeme"',

        'username = "admin"',

        'token_expiry = "2026-12-31"',

        'secret = "aaaaaaaaaaaa"'
    ]
)
def test_ignored_candidates(source):

    findings, incomplete = SecretScanner().scan_file(
        "config.py",

        source
    )

    assert findings == []

    assert not incomplete

def test_annotated_assignment():

    findings, _ = SecretScanner().scan_file(
        "config.py",

        'password: str = "synthetic-pass-123"'
    )

    assert len(findings) == 1

    assert findings[0].rule_id == "SEC-001"


def test_attribute_assignment():

    findings, _ = SecretScanner().scan_file(
        "config.py",

        'self.password = "synthetic-pass-123"'
    )

    assert len(findings) == 1


def test_duplicate_detection_removed():

    findings, _ = SecretScanner().scan_file(
        "config.py",

        'password = "synthetic-pass-123"'
    )

    assert len(findings) == 1


def test_json_secret():

    findings, _ = SecretScanner().scan_file(
        "config.json",

        '{"api_key": "synthetic-key-12345"}'
    )

    assert len(findings) == 1

    assert findings[0].rule_id == "SEC-002"


def test_yaml_secret():

    findings, _ = SecretScanner().scan_file(
        "config.yaml",

        'password: "synthetic-pass-123"'
    )

    assert len(findings) == 1


def test_unsupported_file():

    findings, incomplete = SecretScanner().scan_file(
        "image.png",

        'password = "synthetic-pass-123"'
    )

    assert findings == []

    assert not incomplete

def test_secret_not_serialized():

    secret = "synthetic-private-value-123"

    findings, _ = SecretScanner().scan_file(
        "config.py",

        f'password = "{secret}"'
    )

    assert findings

    serialized = findings[0].model_dump_json()

    assert secret not in serialized

    assert "[REDACTED]" in serialized


def test_security_metadata():

    findings, _ = SecretScanner().scan_file(
        "config.py",

        'password = "synthetic-pass-123"'
    )

    finding = findings[0]

    assert finding.security.scanner == (
        SecurityScannerType.SECRET_SCANNER
    )

    assert finding.security.references[
        0
    ].identifier == "CWE-798"

    assert finding.security.cvss_score is None


def test_deterministic_fingerprint():

    scanner = SecretScanner()

    source = 'password = "synthetic-pass-123"'

    first, _ = scanner.scan_file(
        "config.py",

        source
    )

    second, _ = scanner.scan_file(
        "config.py",

        source
    )

    assert first[0].fingerprint == (
        second[0].fingerprint
    )

import app.scanners.security.secret_scanner as scanner_module


def test_file_size_limit(monkeypatch):

    monkeypatch.setattr(
        scanner_module,

        "MAX_SECURITY_SOURCE_BYTES",

        10
    )

    findings, incomplete = SecretScanner().scan_file(
        "config.py",

        'password = "synthetic-pass-123"'
    )

    assert findings == []

    assert incomplete


def test_file_finding_limit(monkeypatch):

    monkeypatch.setattr(
        scanner_module,

        "MAX_SECRET_FINDINGS_PER_FILE",

        2
    )

    source = "\n".join(
        f'password_{index} = "synthetic-pass-{index}"'

        for index in range(5)
    )

    findings, incomplete = SecretScanner().scan_file(
        "config.py",

        source
    )

    assert len(findings) == 2

    assert incomplete


def test_long_line_limit(monkeypatch):

    monkeypatch.setattr(
        scanner_module,

        "MAX_SECURITY_LINE_LENGTH",

        10
    )

    _, incomplete = SecretScanner().scan_file(
        "config.json",

        '{"password": "synthetic-pass-123"}'
    )

    assert incomplete


def test_invalid_python_text_fallback():

    findings, incomplete = SecretScanner().scan_file(
        "broken.py",

        'password = "synthetic-pass-123"\ndef broken('
    )

    assert len(findings) == 1

    assert incomplete

def test_repository_secret_scan():

    context = make_context({
        "config.py": (
            'password = "synthetic-pass-123"'
        ),

        "main.py": (
            "value = 1"
        )
    })

    result = SecretScanner().analyze(
        context
    )

    assert result.status == AnalysisStatus.SUCCESS

    assert result.statistics.scanned_files == 2

    assert result.statistics.total_findings == 1

    assert result.statistics.affected_files == 1


def test_clean_repository():

    context = make_context({
        "main.py": "value = 1"
    })

    result = SecretScanner().analyze(context)

    assert result.findings == []

    assert result.status == AnalysisStatus.SUCCESS


def test_repository_scan_limit(monkeypatch):

    monkeypatch.setattr(
        scanner_module,

        "MAX_SECRET_SCAN_FILES",

        1
    )

    context = make_context({
        "first.py": "value = 1",

        "second.py": "value = 2"
    })

    result = SecretScanner().analyze(context)

    assert result.status == AnalysisStatus.PARTIAL

    assert result.statistics.scanned_files == 1

    assert result.statistics.skipped_files == 1

    assert result.scan_limit_reached


def test_repository_finding_limit(monkeypatch):

    monkeypatch.setattr(
        scanner_module,

        "MAX_SECRET_FINDINGS",

        1
    )

    context = make_context({
        "first.py": (
            'password = "synthetic-pass-123"'
        ),

        "second.py": (
            'password = "synthetic-pass-456"'
        )
    })

    result = SecretScanner().analyze(context)

    assert len(result.findings) == 1

    assert result.findings_truncated

    assert result.status == AnalysisStatus.PARTIAL


def test_repository_report_redaction():

    secret = "synthetic-private-value-123"

    context = make_context({
        "config.py": f'password = "{secret}"'
    })

    result = SecretScanner().analyze(context)

    assert secret not in result.model_dump_json()


def test_truncated_repository_tree():

    context = make_context(
        {
            "main.py": "value = 1"
        },

        truncated=True
    )

    result = SecretScanner().analyze(context)

    assert result.tree_truncated

    assert result.status == AnalysisStatus.PARTIAL