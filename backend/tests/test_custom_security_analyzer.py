from app.analyzers.security.custom_ast_analyzer import (
    CustomASTSecurityAnalyzer,
)

from app.schemas.intelligence import AnalysisStatus

from app.schemas.security import (
    SecurityFinding,
    SecurityScannerType,
)

from test_code_quality_analyzer import make_context


def test_detects_dangerous_function():

    context = make_context({
        "main.py": (
            "def calculate(expression):\n"
            "    return eval(expression)\n"
        )
    })

    result = CustomASTSecurityAnalyzer().analyze(
        context
    )

    assert result.status == AnalysisStatus.SUCCESS

    assert any(
        finding.rule_id == "SEC-008"
        for finding in result.findings
    )


def test_clean_python_file():

    context = make_context({
        "main.py": (
            "def add(a, b):\n"
            "    return a + b\n"
        )
    })

    result = CustomASTSecurityAnalyzer().analyze(
        context
    )

    assert result.status == AnalysisStatus.SUCCESS
    assert result.findings == []
    assert result.statistics.analyzed_files == 1


def test_no_python_files():

    context = make_context({
        "README.md": "# Example project"
    })

    result = CustomASTSecurityAnalyzer().analyze(
        context
    )

    assert result.status == AnalysisStatus.SKIPPED
    assert result.findings == []


def test_invalid_python_file():

    context = make_context({
        "main.py": "def broken("
    })

    result = CustomASTSecurityAnalyzer().analyze(
        context
    )

    assert result.status == AnalysisStatus.FAILED
    assert result.statistics.failed_files == 1


def test_partial_python_analysis():

    context = make_context({
        "main.py": "print('hello')",
        "broken.py": "def broken(",
    })

    result = CustomASTSecurityAnalyzer().analyze(
        context
    )

    assert result.status == AnalysisStatus.PARTIAL
    assert result.statistics.analyzed_files == 1
    assert result.statistics.failed_files == 1


def test_security_finding_metadata():

    context = make_context({
        "main.py": "eval(expression)"
    })

    result = CustomASTSecurityAnalyzer().analyze(
        context
    )

    assert result.findings

    for finding in result.findings:

        assert isinstance(
            finding,
            SecurityFinding,
        )

        assert finding.security.scanner == (
            SecurityScannerType.CUSTOM_AST
        )


def test_statistics_consistency():

    context = make_context({
        "main.py": (
            "eval(expression)\n"
            "exec(source)\n"
        )
    })

    result = CustomASTSecurityAnalyzer().analyze(
        context
    )

    stats = result.statistics

    assert stats.total_findings == len(
        result.findings
    )

    assert stats.severity_counts.total == len(
        result.findings
    )

    assert sum(
        stats.finding_type_counts.values()
    ) == len(result.findings)


def test_truncated_tree():

    context = make_context(
        {"main.py": "print('hello')"},
        truncated=True,
    )

    result = CustomASTSecurityAnalyzer().analyze(
        context
    )

    assert result.tree_truncated is True
    assert result.status == AnalysisStatus.PARTIAL


def test_security_registry_count():

    analyzer = CustomASTSecurityAnalyzer()

    assert analyzer.registry.total_rules == 23