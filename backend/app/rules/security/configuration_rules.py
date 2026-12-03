from app.rules.base import (
    RuleContext,
    RuleMetadata
)

from app.rules.security.base import BaseSecurityRule

from app.metrics.configuration_analysis import (
    ConfigurationAnalyzer,
    ConfigurationIssueType
)

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence,
    FindingLocation,
    FindingEvidence
)


class BaseConfigurationRule(BaseSecurityRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id=self.RULE_ID,

            name=self.TITLE,

            description=self.DESCRIPTION,

            category=FindingCategory.SECURITY,

            finding_type=self.FINDING_TYPE,

            default_severity=self.SEVERITY
        )

    @property
    def cwe_ids(self):

        return (self.CWE_ID,)

    def analyze(self, context: RuleContext):

        issues = ConfigurationAnalyzer().analyze(
            context.parsed_file.tree
        )

        findings = []

        for issue in issues:

            if issue.issue_type != self.ISSUE_TYPE:

                continue

            node = issue.node

            findings.append(
                self.create_security_finding(
                    location=FindingLocation(
                        file_path=context.parsed_file.path,

                        start_line=node.lineno,

                        end_line=node.end_lineno,

                        start_column=node.col_offset,

                        end_column=node.end_col_offset,

                        symbol=issue.function_name
                    ),

                    description=self.DESCRIPTION,

                    recommendation=self.RECOMMENDATION,

                    confidence=self.CONFIDENCE,

                    evidence=[
                        FindingEvidence(
                            description=(
                                "Detected API: "
                                + issue.function_name
                            )
                        ),

                        FindingEvidence(
                            description=issue.detail
                        )
                    ]
                )
            )

        return findings

class UnsafePickleRule(BaseConfigurationRule):

    RULE_ID = "SEC-025"

    TITLE = "Potentially unsafe Pickle deserialization"

    DESCRIPTION = (
        "An object deserialization API capable of "
        "executing code was detected. Untrusted input "
        "must not be passed to this operation."
    )

    ISSUE_TYPE = ConfigurationIssueType.UNSAFE_PICKLE

    FINDING_TYPE = FindingType.UNSAFE_DESERIALIZATION

    SEVERITY = FindingSeverity.HIGH

    CONFIDENCE = FindingConfidence.MEDIUM

    CWE_ID = "CWE-502"

    RECOMMENDATION = (
        "Avoid deserializing untrusted Pickle data. "
        "Use a safer data format such as JSON with "
        "appropriate schema validation."
    )

class UnsafeYAMLRule(BaseConfigurationRule):

    RULE_ID = "SEC-026"

    TITLE = "Potentially unsafe YAML deserialization"

    DESCRIPTION = (
        "An unsafe YAML loading operation was detected. "
        "Untrusted YAML may cause unintended object "
        "construction or code execution."
    )

    ISSUE_TYPE = ConfigurationIssueType.UNSAFE_YAML

    FINDING_TYPE = FindingType.UNSAFE_DESERIALIZATION

    SEVERITY = FindingSeverity.HIGH

    CONFIDENCE = FindingConfidence.MEDIUM

    CWE_ID = "CWE-502"

    RECOMMENDATION = (
        "Use yaml.safe_load or yaml.safe_load_all "
        "for untrusted YAML. Validate the resulting "
        "data against an expected schema."
    )

class DisabledSSLVerificationRule(BaseConfigurationRule):

    RULE_ID = "SEC-027"

    TITLE = "SSL certificate verification disabled"

    DESCRIPTION = (
        "Certificate verification is explicitly "
        "disabled, potentially exposing network "
        "communication to interception."
    )

    ISSUE_TYPE = ConfigurationIssueType.DISABLED_SSL

    FINDING_TYPE = FindingType.INSECURE_TRANSPORT

    SEVERITY = FindingSeverity.HIGH

    CONFIDENCE = FindingConfidence.HIGH

    CWE_ID = "CWE-295"

    RECOMMENDATION = (
        "Enable certificate and hostname verification. "
        "Configure a trusted certificate authority "
        "when using private certificates."
    )

class InsecureDebugModeRule(BaseConfigurationRule):

    RULE_ID = "SEC-028"

    TITLE = "Application debug mode enabled"

    DESCRIPTION = (
        "Application debug mode is explicitly enabled. "
        "Production deployment with this configuration "
        "may expose sensitive diagnostic information."
    )

    ISSUE_TYPE = ConfigurationIssueType.DEBUG_ENABLED

    FINDING_TYPE = FindingType.INSECURE_CONFIGURATION

    SEVERITY = FindingSeverity.MEDIUM

    CONFIDENCE = FindingConfidence.MEDIUM

    CWE_ID = "CWE-489"

    RECOMMENDATION = (
        "Disable debug mode in production and use "
        "environment-specific configuration with "
        "controlled diagnostic logging."
    )

class UnsafeXMLParsingRule(BaseConfigurationRule):

    RULE_ID = "SEC-029"

    TITLE = "Potentially unsafe XML entity resolution"

    DESCRIPTION = (
        "XML entity resolution is explicitly enabled. "
        "Depending on parser settings and input, "
        "external entities may expose local or "
        "remote resources."
    )

    ISSUE_TYPE = ConfigurationIssueType.UNSAFE_XML

    FINDING_TYPE = FindingType.INSECURE_CONFIGURATION

    SEVERITY = FindingSeverity.MEDIUM

    CONFIDENCE = FindingConfidence.MEDIUM

    CWE_ID = "CWE-611"

    RECOMMENDATION = (
        "Disable external entity resolution and "
        "unnecessary DTD processing. Use hardened "
        "XML parsing configurations for untrusted data."
    )

class InsecureTemporaryFileRule(BaseConfigurationRule):

    RULE_ID = "SEC-030"

    TITLE = "Insecure temporary filename creation"

    DESCRIPTION = (
        "A temporary filename is generated without "
        "atomically creating the corresponding file. "
        "This may introduce a race condition."
    )

    ISSUE_TYPE = ConfigurationIssueType.INSECURE_TEMP_FILE

    FINDING_TYPE = FindingType.INSECURE_CONFIGURATION

    SEVERITY = FindingSeverity.MEDIUM

    CONFIDENCE = FindingConfidence.HIGH

    CWE_ID = "CWE-377"

    RECOMMENDATION = (
        "Use tempfile.mkstemp or "
        "tempfile.NamedTemporaryFile to securely "
        "create temporary files."
    )