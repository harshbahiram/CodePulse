import re

from dataclasses import dataclass

from app.schemas.finding import (
    FindingSeverity,
    FindingConfidence
)


@dataclass(frozen=True, slots=True)
class SecretPattern:

    rule_id: str

    title: str

    pattern: re.Pattern

    severity: FindingSeverity

    confidence: FindingConfidence

    cwe_id: str = "CWE-798"


SECRET_PATTERNS = (

    SecretPattern(
        rule_id="SEC-003",

        title="Potential GitHub access token",

        pattern=re.compile(
            r"\b(?:gh[pousr]_[A-Za-z0-9]{36,255}"
            r"|github_pat_[A-Za-z0-9_]{20,255})\b"
        ),

        severity=FindingSeverity.HIGH,

        confidence=FindingConfidence.HIGH
    ),

    SecretPattern(
        rule_id="SEC-004",

        title="Potential AWS access key identifier",

        pattern=re.compile(
            r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"
        ),

        severity=FindingSeverity.MEDIUM,

        confidence=FindingConfidence.HIGH
    ),

    SecretPattern(
        rule_id="SEC-005",

        title="Potential private key material",

        pattern=re.compile(
            r"-----BEGIN "
            r"(?:(?:RSA|EC|DSA|OPENSSH|ENCRYPTED) )?"
            r"PRIVATE KEY-----"
        ),

        severity=FindingSeverity.HIGH,

        confidence=FindingConfidence.MEDIUM,

        cwe_id="CWE-321"
    ),

    SecretPattern(
        rule_id="SEC-006",

        title="Potential database connection credentials",

        pattern=re.compile(
            r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?"
            r"|redis|rediss)"
            r"(?:\+[A-Za-z0-9_]+)?://"
            r"[^/\s:@]+:"
            r"(?P<secret>[^@\s/]+)@",
            re.IGNORECASE
        ),

        severity=FindingSeverity.HIGH,

        confidence=FindingConfidence.MEDIUM
    )
)


ASSIGNMENT_PATTERN = re.compile(
    r"""(?<![\w.-])"""
    r"""["']?(?P<name>[A-Za-z_][A-Za-z0-9_-]{0,100})["']?"""
    r"""\s*[:=]\s*"""
    r"""(?P<quote>["'])"""
    r"""(?P<secret>[^"'\r\n]{1,4096})"""
    r"""(?P=quote)"""
)