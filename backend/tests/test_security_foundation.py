import pytest

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence,
    FindingLocation
)

from app.schemas.security import (
    SecurityFinding,
    SecurityMetadata,
    SecurityScannerType,
    VulnerabilityReference,
    SecurityAnalysisStatistics,
    SecurityAnalysisResult
)

from app.schemas.intelligence import AnalysisStatus

from app.rules.base import RuleMetadata

from app.rules.security.base import BaseSecurityRule

from app.rules.security.default_registry import (
    create_default_security_registry
)

from app.rules.quality.default_registry import (
    create_default_quality_registry
)

from app.parsers.python_parser import PythonASTParser

from app.rules.engine import RuleEngine


def make_security_finding(**kwargs):

    data = {
        "rule_id": "SEC-001",

        "title": "Test security finding",

        "description": "Potential security weakness",

        "finding_type": FindingType.HARDCODED_SECRET,

        "severity": FindingSeverity.HIGH,

        "confidence": FindingConfidence.MEDIUM,

        "location": FindingLocation(
            file_path="main.py",
            start_line=1
        ),

        "recommendation": "Review the weakness",

        "security": SecurityMetadata(
            scanner=SecurityScannerType.CUSTOM_AST
        )
    }

    data.update(kwargs)

    return SecurityFinding(**data)

@pytest.mark.parametrize(
    "identifier",
    [
        "CWE-89",
        "CWE-78",
        "CWE-798",
        "CWE-502"
    ]
)
def test_valid_cwe(identifier):

    reference = VulnerabilityReference(
        reference_type="cwe",
        identifier=identifier
    )

    assert reference.identifier == identifier


@pytest.mark.parametrize(
    "identifier",
    [
        "CWE-0",
        "CWE-ABC",
        "89",
        "INVALID"
    ]
)
def test_invalid_cwe(identifier):

    with pytest.raises(ValueError):

        VulnerabilityReference(
            reference_type="cwe",
            identifier=identifier
        )


def test_valid_cve_format():

    reference = VulnerabilityReference(
        reference_type="cve",
        identifier="CVE-2024-12345"
    )

    assert reference.identifier == "CVE-2024-12345"


def test_invalid_cve_format():

    with pytest.raises(ValueError):

        VulnerabilityReference(
            reference_type="cve",
            identifier="CVE-24-12"
        )

def test_default_cvss_is_unavailable():

    metadata = SecurityMetadata(
        scanner=SecurityScannerType.CUSTOM_AST
    )

    assert metadata.cvss_score is None


def test_valid_cvss():

    metadata = SecurityMetadata(
        scanner=SecurityScannerType.OSV,

        cvss_score=9.8,

        cvss_version="3.1",

        cvss_source="Test fixture"
    )

    assert metadata.cvss_score == 9.8


@pytest.mark.parametrize(
    "score",
    [-1, 10.1, 100]
)
def test_invalid_cvss(score):

    with pytest.raises(ValueError):

        SecurityMetadata(
            scanner=SecurityScannerType.OSV,

            cvss_score=score,

            cvss_version="3.1",

            cvss_source="Test fixture"
        )


def test_cvss_requires_source_and_version():

    with pytest.raises(ValueError):

        SecurityMetadata(
            scanner=SecurityScannerType.OSV,

            cvss_score=8.5
        )

def test_security_finding_category():

    finding = make_security_finding()

    assert finding.category == (
        FindingCategory.SECURITY
    )


def test_invalid_security_category():

    with pytest.raises(ValueError):

        make_security_finding(
            category=FindingCategory.CODE_QUALITY
        )


def test_security_fingerprint():

    first = make_security_finding()

    second = make_security_finding()

    assert first.fingerprint == second.fingerprint

    assert len(first.fingerprint) == 64


def test_security_finding_serialization():

    finding = make_security_finding()

    restored = SecurityFinding.model_validate_json(
        finding.model_dump_json()
    )

    assert restored == finding


def test_empty_security_statistics():

    statistics = SecurityAnalysisStatistics()

    assert statistics.total_findings == 0

    assert statistics.analyzed_files == 0


def test_inconsistent_file_statistics():

    with pytest.raises(ValueError):

        SecurityAnalysisStatistics(
            total_candidate_files=2,

            analyzed_files=1
        )


def test_inconsistent_finding_statistics():

    with pytest.raises(ValueError):

        SecurityAnalysisStatistics(
            total_findings=1
        )


def test_empty_security_result():

    result = SecurityAnalysisResult(
        analyzer_name="security_analyzer",

        status=AnalysisStatus.SKIPPED
    )

    assert result.findings == []

    assert result.statistics.total_findings == 0


def test_inconsistent_security_result():

    with pytest.raises(ValueError):

        SecurityAnalysisResult(
            analyzer_name="security_analyzer",

            status=AnalysisStatus.SUCCESS,

            findings=[
                make_security_finding()
            ]
        )

class SampleSecurityRule(BaseSecurityRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="SEC-999",

            name="Sample security rule",

            description="Security architecture test",

            category=FindingCategory.SECURITY,

            finding_type=FindingType.DANGEROUS_FUNCTION,

            default_severity=FindingSeverity.HIGH
        )

    @property
    def cwe_ids(self):

        return ("CWE-95",)

    def analyze(self, context):

        return [
            self.create_security_finding(
                location=FindingLocation(
                    file_path=context.parsed_file.path,

                    start_line=1
                ),

                description="Synthetic test finding",

                recommendation="Review the test issue"
            )
        ]


def test_base_security_rule():

    rule = SampleSecurityRule()

    parsed = PythonASTParser().parse(
        "main.py",
        "value = 1"
    )

    from app.rules.base import RuleContext

    findings = rule.analyze(
        RuleContext(parsed_file=parsed)
    )

    assert len(findings) == 1

    assert isinstance(
        findings[0],
        SecurityFinding
    )

    assert findings[0].security.references[
        0
    ].identifier == "CWE-95"


def test_security_rule_engine_compatibility():

    registry = create_default_security_registry()

    registry.register(
        SampleSecurityRule()
    )

    parsed = PythonASTParser().parse(
        "main.py",
        "value = 1"
    )

    result = RuleEngine(registry).execute({
        parsed.path: parsed
    })

    assert len(result.findings) == 1

    assert isinstance(
        result.findings[0],
        SecurityFinding
    )

    assert result.findings[0].security.scanner == (
        SecurityScannerType.CUSTOM_AST
    )


# def test_security_registry_initially_empty():

#     registry = create_default_security_registry()

#     assert registry.total_rules == 12


def test_quality_registry_unaffected():

    registry = create_default_quality_registry()

    assert registry.total_rules == 15

def test_security_registry_initialized():

    registry = create_default_security_registry()

    assert registry.total_rules == 17