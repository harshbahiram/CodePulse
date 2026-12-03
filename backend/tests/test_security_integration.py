from app.analyzers.security.custom_ast_analyzer import (
    CustomASTSecurityAnalyzer,
)

from app.scanners.security.secret_scanner import (
    SecretScanner,
)

from app.schemas.intelligence import AnalysisStatus

from app.schemas.security import SecurityScannerType

from app.schemas.security_assessment import (
    SecurityAssessmentStatus,
)

from test_code_quality_analyzer import make_context

from test_security_orchestrator import (
    make_scanner,
    make_orchestrator,
)


SYNTHETIC_SECRET = "SyntheticTestPassword_92847"


def build_context():

    return make_context({
        "main.py": (
            "import os\n"
            "import pickle\n"
            "import hashlib\n"
            "import requests\n"
            "\n"
            f'password = "{SYNTHETIC_SECRET}"\n'
            "\n"
            "def process(expression, command, payload):\n"
            "    eval(expression)\n"
            "    os.system(command)\n"
            "    pickle.loads(payload)\n"
            "\n"
            "def digest(data):\n"
            "    return hashlib.md5(data)\n"
            "\n"
            "def fetch(url):\n"
            "    return requests.get(url, verify=False)\n"
        )
    })


def build_orchestrator():

    return make_orchestrator(
        custom_ast=CustomASTSecurityAnalyzer(),
        secrets=SecretScanner(),
        bandit=make_scanner("bandit"),
        dependencies=make_scanner(
            "dependencies",
            total=0,
            analyzed=0,
            status=AnalysisStatus.SKIPPED,
        ),
    )


def test_multiple_security_categories():

    result = build_orchestrator().analyze(
        build_context()
    )

    rule_ids = {
        finding.rule_id
        for finding in result.findings
    }

    expected_rules = {
        "SEC-001",
        "SEC-008",
        "SEC-016",
        "SEC-020",
        "SEC-025",
        "SEC-027",
    }

    assert expected_rules.issubset(rule_ids)


def test_real_scanner_attribution():

    result = build_orchestrator().analyze(
        build_context()
    )

    scanners = {
        finding.security.scanner
        for finding in result.findings
    }

    assert SecurityScannerType.CUSTOM_AST in scanners

    assert SecurityScannerType.SECRET_SCANNER in scanners


def test_secret_not_exposed_in_pipeline():

    result = build_orchestrator().analyze(
        build_context()
    )

    serialized = result.model_dump_json()

    assert SYNTHETIC_SECRET not in serialized


def test_finding_counts_consistent():

    result = build_orchestrator().analyze(
        build_context()
    )

    assessment = result.assessment

    assert len(result.findings) == (
        assessment.unique_findings
    )

    assert len(result.finding_groups) == (
        assessment.unique_findings
    )

    assert assessment.original_findings == (
        assessment.unique_findings
        + assessment.duplicate_findings
    )

    assert assessment.severity_counts.total == (
        assessment.unique_findings
    )


def test_pipeline_json_serialization():

    result = build_orchestrator().analyze(
        build_context()
    )

    data = result.model_dump(mode="json")

    assert "assessment" in data
    assert "findings" in data
    assert "scanners" in data

    assert "statistics" in data["scanners"]["custom_ast"]

    assert "statistics" in data["scanners"]["secrets"]


def test_security_score_within_bounds():

    result = build_orchestrator().analyze(
        build_context()
    )

    assert result.assessment.score is not None

    assert 0 <= result.assessment.score <= 100


def test_real_findings_survive_bandit_failure():

    orchestrator = build_orchestrator()

    orchestrator.bandit_scanner.analyze.side_effect = (
        RuntimeError("Synthetic Bandit failure")
    )

    result = orchestrator.analyze(
        build_context()
    )

    assert result.findings

    assert result.status == AnalysisStatus.PARTIAL

    assert result.assessment.status == (
        SecurityAssessmentStatus.PROVISIONAL
    )


def test_clean_source_code():

    context = make_context({
        "main.py": (
            "def add(a, b):\n"
            "    return a + b\n"
        )
    })

    result = build_orchestrator().analyze(
        context
    )

    assert result.findings == []

    assert result.assessment.score == 100


def test_incomplete_retrieval():

    result = build_orchestrator().analyze(
        build_context(),
        retrieval_incomplete=True,
    )

    assert result.status == AnalysisStatus.PARTIAL

    assert result.assessment.status == (
        SecurityAssessmentStatus.PROVISIONAL
    )


def test_deterministic_security_findings():

    orchestrator = build_orchestrator()

    first = orchestrator.analyze(
        build_context()
    )

    second = orchestrator.analyze(
        build_context()
    )

    first_ids = [
        finding.fingerprint
        for finding in first.findings
    ]

    second_ids = [
        finding.fingerprint
        for finding in second.findings
    ]

    assert first_ids == second_ids

    assert first.assessment.score == (
        second.assessment.score
    )