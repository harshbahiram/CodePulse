from app.metrics.security_deduplication import (
    SecurityFindingDeduplicator,
)

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence,
    FindingLocation,
)

from app.schemas.security import (
    SecurityFinding,
    SecurityMetadata,
    SecurityScannerType,
    VulnerabilityReference,
)


def make_finding(
    rule_id="SEC-008",
    scanner=SecurityScannerType.CUSTOM_AST,
    severity=FindingSeverity.HIGH,
    confidence=FindingConfidence.HIGH,
    finding_type=FindingType.DANGEROUS_FUNCTION,
    path="main.py",
    line=10,
    column=4,
    cwe="CWE-95",
):

    references = []

    if cwe is not None:

        references.append(
            VulnerabilityReference(
                reference_type="cwe",
                identifier=cwe,
            )
        )

    return SecurityFinding(
        rule_id=rule_id,
        title="Synthetic security finding",
        description="Synthetic test description",
        category=FindingCategory.SECURITY,
        finding_type=finding_type,
        severity=severity,
        confidence=confidence,
        location=FindingLocation(
            file_path=path,
            start_line=line,
            start_column=column,
        ),
        recommendation="Review the affected operation",
        security=SecurityMetadata(
            scanner=scanner,
            scanner_rule_id=rule_id,
            references=references,
        ),
    )


def make_bandit_finding(**overrides):

    values = {
        "rule_id": "BANDIT-307",
        "scanner": SecurityScannerType.BANDIT,
        "severity": FindingSeverity.MEDIUM,
    }

    values.update(overrides)

    return make_finding(**values)


def test_empty_findings():

    result = (
        SecurityFindingDeduplicator()
        .deduplicate([])
    )

    assert result.original_findings == 0
    assert result.unique_findings == 0
    assert result.duplicate_findings == 0


def test_single_finding():

    finding = make_finding()

    result = (
        SecurityFindingDeduplicator()
        .deduplicate([finding])
    )

    assert result.unique_findings == 1
    assert result.duplicate_findings == 0


def test_exact_fingerprint_duplicate():

    finding = make_finding()

    result = (
        SecurityFindingDeduplicator()
        .deduplicate([finding, finding])
    )

    assert result.original_findings == 2
    assert result.unique_findings == 1
    assert result.duplicate_findings == 1


def test_cross_scanner_duplicate():

    result = (
        SecurityFindingDeduplicator()
        .deduplicate([
            make_finding(),
            make_bandit_finding(),
        ])
    )

    assert result.unique_findings == 1
    assert result.duplicate_findings == 1


def test_highest_severity_preserved():

    result = (
        SecurityFindingDeduplicator()
        .deduplicate([
            make_finding(),
            make_bandit_finding(),
        ])
    )

    assert (
        result.findings[0].severity
        == FindingSeverity.HIGH
    )


def test_supporting_scanners_preserved():

    result = (
        SecurityFindingDeduplicator()
        .deduplicate([
            make_finding(),
            make_bandit_finding(),
        ])
    )

    group = result.groups[0]

    assert len(group.supporting_findings) == 1

    assert set(group.scanners) == {
        SecurityScannerType.CUSTOM_AST,
        SecurityScannerType.BANDIT,
    }


def test_different_lines_not_merged():

    result = (
        SecurityFindingDeduplicator()
        .deduplicate([
            make_finding(),
            make_bandit_finding(line=11),
        ])
    )

    assert result.unique_findings == 2


def test_different_files_not_merged():

    result = (
        SecurityFindingDeduplicator()
        .deduplicate([
            make_finding(),
            make_bandit_finding(path="other.py"),
        ])
    )

    assert result.unique_findings == 2


def test_different_columns_not_merged():

    result = (
        SecurityFindingDeduplicator()
        .deduplicate([
            make_finding(),
            make_bandit_finding(column=20),
        ])
    )

    assert result.unique_findings == 2


def test_different_cwe_not_merged():

    result = (
        SecurityFindingDeduplicator()
        .deduplicate([
            make_finding(),
            make_bandit_finding(cwe="CWE-78"),
        ])
    )

    assert result.unique_findings == 2


def test_missing_cwe_not_merged():

    result = (
        SecurityFindingDeduplicator()
        .deduplicate([
            make_finding(),
            make_bandit_finding(cwe=None),
        ])
    )

    assert result.unique_findings == 2


def test_missing_column_not_merged():

    result = (
        SecurityFindingDeduplicator()
        .deduplicate([
            make_finding(column=None),
            make_bandit_finding(column=None),
        ])
    )

    assert result.unique_findings == 2


def test_different_finding_types_not_merged():

    result = (
        SecurityFindingDeduplicator()
        .deduplicate([
            make_finding(),
            make_bandit_finding(
                finding_type=FindingType.SQL_INJECTION,
            ),
        ])
    )

    assert result.unique_findings == 2


def test_same_scanner_different_rules_not_merged():

    result = (
        SecurityFindingDeduplicator()
        .deduplicate([
            make_finding(),
            make_finding(rule_id="SEC-009"),
        ])
    )

    assert result.unique_findings == 2


def test_secret_findings_not_heuristically_merged():

    result = (
        SecurityFindingDeduplicator()
        .deduplicate([
            make_finding(
                rule_id="SEC-001",
                scanner=SecurityScannerType.SECRET_SCANNER,
                finding_type=FindingType.HARDCODED_SECRET,
                cwe="CWE-798",
            ),
            make_bandit_finding(
                rule_id="BANDIT-105",
                finding_type=FindingType.HARDCODED_SECRET,
                cwe="CWE-798",
            ),
        ])
    )

    assert result.unique_findings == 2


def test_osv_advisories_not_heuristically_merged():

    result = (
        SecurityFindingDeduplicator()
        .deduplicate([
            make_finding(
                rule_id="DEP-001",
                scanner=SecurityScannerType.OSV,
                finding_type=(
                    FindingType.VULNERABLE_DEPENDENCY
                ),
            ),
            make_finding(
                rule_id="DEP-002",
                scanner=SecurityScannerType.OSV,
                finding_type=(
                    FindingType.VULNERABLE_DEPENDENCY
                ),
            ),
        ])
    )

    assert result.unique_findings == 2


def test_deterministic_output():

    findings = [
        make_finding(),
        make_bandit_finding(),
        make_finding(
            rule_id="SEC-009",
            line=20,
        ),
    ]

    deduplicator = SecurityFindingDeduplicator()

    first = deduplicator.deduplicate(findings)

    second = deduplicator.deduplicate(
        list(reversed(findings))
    )

    assert first.model_dump() == second.model_dump()