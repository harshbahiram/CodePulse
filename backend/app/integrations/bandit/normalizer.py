import re

from pathlib import Path

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence,
    FindingLocation,
    FindingEvidence
)

from app.schemas.security import (
    SecurityFinding,
    SecurityMetadata,
    SecurityScannerType,
    VulnerabilityReference
)


SEVERITY_MAP = {
    "HIGH": FindingSeverity.HIGH,

    "MEDIUM": FindingSeverity.MEDIUM,

    "LOW": FindingSeverity.LOW
}


CONFIDENCE_MAP = {
    "HIGH": FindingConfidence.HIGH,

    "MEDIUM": FindingConfidence.MEDIUM,

    "LOW": FindingConfidence.LOW
}


RULE_TYPE_MAP = {
    "B105": FindingType.HARDCODED_SECRET,

    "B106": FindingType.HARDCODED_SECRET,

    "B107": FindingType.HARDCODED_SECRET,

    "B301": FindingType.UNSAFE_DESERIALIZATION,

    "B303": FindingType.INSECURE_CRYPTOGRAPHY,

    "B304": FindingType.INSECURE_CRYPTOGRAPHY,

    "B305": FindingType.INSECURE_CRYPTOGRAPHY,

    "B307": FindingType.DANGEROUS_FUNCTION,

    "B311": FindingType.INSECURE_RANDOMNESS,

    "B324": FindingType.INSECURE_CRYPTOGRAPHY,

    "B501": FindingType.INSECURE_TRANSPORT,

    "B506": FindingType.UNSAFE_DESERIALIZATION,

    "B602": FindingType.COMMAND_INJECTION,

    "B604": FindingType.COMMAND_INJECTION,

    "B608": FindingType.SQL_INJECTION
}


SAFE_TITLES = {
    "B101": "Assert statement detected",

    "B105": "Potential hardcoded password",

    "B106": "Potential hardcoded password argument",

    "B107": "Potential hardcoded password default",

    "B301": "Potentially unsafe deserialization",

    "B307": "Potentially unsafe eval usage",

    "B311": "Non-cryptographic randomness detected",

    "B324": "Potentially insecure hash algorithm",

    "B501": "Certificate verification disabled",

    "B506": "Potentially unsafe YAML loading",

    "B602": "Potential shell injection risk",

    "B608": "Potential SQL injection risk"
}

class BanditFindingNormalizer:

    @staticmethod
    def resolve_path(filename, mapping):

        if not isinstance(filename, str):

            return None

        normalized = filename.replace("\\", "/")

        basename = Path(normalized).name

        return mapping.get(basename)

    @staticmethod
    def _normalize_references(issue):

        cwe = issue.get("issue_cwe")

        if not isinstance(cwe, dict):

            return []

        identifier = cwe.get("id")

        if (
            type(identifier) is int
            and identifier > 0
        ):

            return [
                VulnerabilityReference(
                    reference_type="cwe",

                    identifier=f"CWE-{identifier}"
                )
            ]

        return []

    @staticmethod
    def _recommendation(finding_type):

        recommendations = {

            FindingType.HARDCODED_SECRET: (
                "Remove embedded credentials, rotate "
                "exposed secrets and use secure "
                "secret management."
            ),

            FindingType.SQL_INJECTION: (
                "Use parameterized SQL queries "
                "and validate untrusted inputs."
            ),

            FindingType.COMMAND_INJECTION: (
                "Avoid shell execution where possible "
                "and validate command arguments."
            ),

            FindingType.UNSAFE_DESERIALIZATION: (
                "Avoid deserializing untrusted objects. "
                "Use safer formats and schema validation."
            ),

            FindingType.INSECURE_TRANSPORT: (
                "Enable certificate verification "
                "and use trusted TLS configuration."
            ),

            FindingType.INSECURE_RANDOMNESS: (
                "Use a cryptographically secure "
                "random generator for sensitive values."
            ),

            FindingType.INSECURE_CRYPTOGRAPHY: (
                "Use appropriate modern cryptographic "
                "algorithms and secure configurations."
            ),

            FindingType.DANGEROUS_FUNCTION: (
                "Replace dangerous dynamic execution "
                "with explicit, validated operations."
            )
        }

        return recommendations.get(
            finding_type,

            "Review the reported operation and apply "
            "the corresponding Bandit security guidance."
        )

    def normalize(
        self,
        issue: dict,
        mapping: dict[str, str]
    ) -> SecurityFinding | None:

        if not isinstance(issue, dict):

            return None

        test_id = issue.get("test_id")

        if not isinstance(test_id, str):

            return None

        if not re.fullmatch(
            r"B[0-9]{3}",
            test_id
        ):

            return None

        path = self.resolve_path(
            issue.get("filename"),
            mapping
        )

        if path is None:

            return None

        line = issue.get("line_number")

        if type(line) is not int or line < 1:

            return None

        severity_value = issue.get(
            "issue_severity"
        )

        confidence_value = issue.get(
            "issue_confidence"
        )

        severity = SEVERITY_MAP.get(
            severity_value
            if isinstance(severity_value, str)
            else "",

            FindingSeverity.INFO
        )

        confidence = CONFIDENCE_MAP.get(
            confidence_value
            if isinstance(confidence_value, str)
            else "",

            FindingConfidence.LOW
        )

        finding_type = RULE_TYPE_MAP.get(
            test_id,

            FindingType.INSECURE_CONFIGURATION
        )

        column = issue.get("col_offset")

        if type(column) is not int or column < 0:

            column = None

        title = SAFE_TITLES.get(
            test_id,

            f"Bandit security check {test_id}"
        )

        return SecurityFinding(

            rule_id=f"BANDIT-{test_id[1:]}",

            title=title,

            description=(
                f"Bandit security check {test_id} "
                "reported a potential security weakness."
            ),

            category=FindingCategory.SECURITY,

            finding_type=finding_type,

            severity=severity,

            confidence=confidence,

            location=FindingLocation(
                file_path=path,

                start_line=line,

                start_column=column
            ),

            recommendation=self._recommendation(
                finding_type
            ),

            evidence=[
                FindingEvidence(
                    description=(
                        f"Detected by Bandit check {test_id}"
                    )
                )
            ],

            security=SecurityMetadata(
                scanner=SecurityScannerType.BANDIT,

                scanner_rule_id=test_id,

                references=self._normalize_references(
                    issue
                )
            )
        )