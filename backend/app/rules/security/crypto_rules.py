from abc import abstractmethod

from app.rules.base import (
    RuleContext,
    RuleMetadata
)

from app.rules.security.base import BaseSecurityRule

from app.metrics.crypto_analysis import (
    CryptographyAnalyzer,
    CryptoIssueType
)

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence,
    FindingLocation,
    FindingEvidence
)

class BaseCryptographyRule(BaseSecurityRule):

    @property
    @abstractmethod
    def issue_type(self):

        raise NotImplementedError

    @property
    @abstractmethod
    def recommendation(self):

        raise NotImplementedError

    @property
    def confidence(self):

        return FindingConfidence.MEDIUM

    def analyze(self, context: RuleContext):

        issues = CryptographyAnalyzer().analyze(
            context.parsed_file.tree
        )

        findings = []

        for issue in issues:

            if issue.issue_type != self.issue_type:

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

                    description=self.metadata.description,

                    recommendation=self.recommendation,

                    confidence=self.confidence,

                    evidence=[
                        FindingEvidence(
                            description=(
                                "Cryptographic operation: "
                                + issue.function_name
                            )
                        ),

                        FindingEvidence(
                            description=(
                                "Detected algorithm or mode: "
                                + issue.algorithm
                            )
                        )
                    ]
                )
            )

        return findings

class WeakMD5Rule(BaseCryptographyRule):

    @property
    def cwe_ids(self):

        return ("CWE-328",)

    @property
    def issue_type(self):

        return CryptoIssueType.WEAK_MD5

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="SEC-020",

            name="Potentially insecure MD5 hashing",

            description=(
                "MD5 hashing was detected. MD5 is not "
                "collision resistant and should not be "
                "used for security-sensitive hashing."
            ),

            category=FindingCategory.SECURITY,

            finding_type=(
                FindingType.INSECURE_CRYPTOGRAPHY
            ),

            default_severity=FindingSeverity.MEDIUM
        )

    @property
    def recommendation(self):

        return (
            "Use SHA-256 or SHA-3 for appropriate "
            "general-purpose security hashing. "
            "For password storage, use Argon2id, "
            "scrypt or bcrypt."
        )

class WeakSHA1Rule(BaseCryptographyRule):

    @property
    def cwe_ids(self):

        return ("CWE-328",)

    @property
    def issue_type(self):

        return CryptoIssueType.WEAK_SHA1

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="SEC-021",

            name="Potentially insecure SHA-1 hashing",

            description=(
                "SHA-1 hashing was detected. SHA-1 "
                "has known collision weaknesses and "
                "is unsuitable for many modern "
                "security-sensitive applications."
            ),

            category=FindingCategory.SECURITY,

            finding_type=(
                FindingType.INSECURE_CRYPTOGRAPHY
            ),

            default_severity=FindingSeverity.MEDIUM
        )

    @property
    def recommendation(self):

        return (
            "Replace security-sensitive SHA-1 usage "
            "with an appropriate modern algorithm. "
            "Use a dedicated password hashing "
            "algorithm for password storage."
        )

class InsecureRandomnessRule(BaseCryptographyRule):

    @property
    def cwe_ids(self):

        return ("CWE-338",)

    @property
    def issue_type(self):

        return CryptoIssueType.INSECURE_RANDOM

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="SEC-022",

            name="Potentially insecure random number generation",

            description=(
                "A non-cryptographic random number "
                "generator is used in a potentially "
                "security-sensitive context."
            ),

            category=FindingCategory.SECURITY,

            finding_type=(
                FindingType.INSECURE_RANDOMNESS
            ),

            default_severity=FindingSeverity.MEDIUM
        )

    @property
    def recommendation(self):

        return (
            "Use the secrets module or a suitable "
            "cryptographically secure random number "
            "generator for tokens, passwords, "
            "security keys and other sensitive values."
        )

class WeakEncryptionAlgorithmRule(BaseCryptographyRule):

    @property
    def cwe_ids(self):

        return ("CWE-327",)

    @property
    def issue_type(self):

        return CryptoIssueType.WEAK_CIPHER

    @property
    def confidence(self):

        return FindingConfidence.HIGH

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="SEC-023",

            name="Weak or obsolete encryption algorithm",

            description=(
                "A weak or obsolete encryption "
                "algorithm constructor was detected."
            ),

            category=FindingCategory.SECURITY,

            finding_type=(
                FindingType.INSECURE_CRYPTOGRAPHY
            ),

            default_severity=FindingSeverity.HIGH
        )

    @property
    def recommendation(self):

        return (
            "Migrate to a supported authenticated "
            "encryption algorithm such as AES-GCM "
            "or ChaCha20-Poly1305. Follow the library's "
            "key and nonce management requirements."
        )

class InsecureECBModeRule(BaseCryptographyRule):

    @property
    def cwe_ids(self):

        return ("CWE-327",)

    @property
    def issue_type(self):

        return CryptoIssueType.ECB_MODE

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="SEC-024",

            name="Potentially insecure ECB encryption mode",

            description=(
                "ECB encryption mode was detected. "
                "ECB can reveal patterns in encrypted "
                "data because identical plaintext "
                "blocks produce identical ciphertext."
            ),

            category=FindingCategory.SECURITY,

            finding_type=(
                FindingType.INSECURE_CRYPTOGRAPHY
            ),

            default_severity=FindingSeverity.HIGH
        )

    @property
    def recommendation(self):

        return (
            "Use an appropriate authenticated "
            "encryption mode such as AES-GCM. "
            "Ensure nonce uniqueness and verify "
            "authentication tags during decryption."
        )

