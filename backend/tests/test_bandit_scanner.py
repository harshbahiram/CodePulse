from unittest.mock import Mock

from app.integrations.bandit.runner import (
    BanditRunner,
    BanditExecutionResult
)

from app.integrations.bandit.exceptions import (
    BanditTimeoutError
)

from app.scanners.security.bandit_scanner import (
    BanditScanner
)

from app.schemas.intelligence import (
    AnalysisStatus
)

from test_code_quality_analyzer import make_context


def make_issue():

    return {
        "test_id": "B307",

        "filename": "source_00001.py",

        "line_number": 1,

        "col_offset": 0,

        "issue_severity": "MEDIUM",

        "issue_confidence": "HIGH"
    }


def make_runner(results=None, errors=None):

    runner = Mock(spec=BanditRunner)

    runner.run.return_value = BanditExecutionResult(
        payload={
            "results": results or [],

            "errors": errors or []
        },

        file_mapping={
            "source_00001.py": "main.py"
        },

        return_code=1 if results else 0
    )

    return runner


def test_successful_scan():

    context = make_context({
        "main.py": "eval(user_input)"
    })

    runner = make_runner(
        results=[make_issue()]
    )

    result = BanditScanner(
        runner=runner
    ).analyze(context)

    assert result.status == AnalysisStatus.SUCCESS

    assert result.statistics.scanned_files == 1

    assert result.statistics.total_findings == 1

    assert result.findings[0].rule_id == "BANDIT-307"


def test_clean_repository():

    context = make_context({
        "main.py": "print('hello')"
    })

    result = BanditScanner(
        runner=make_runner()
    ).analyze(context)

    assert result.status == AnalysisStatus.SUCCESS

    assert result.findings == []


def test_no_python_files():

    context = make_context({
        "README.md": "Example project"
    })

    runner = make_runner()

    result = BanditScanner(
        runner=runner
    ).analyze(context)

    assert result.status == AnalysisStatus.SKIPPED

    runner.run.assert_not_called()


def test_duplicate_findings():

    context = make_context({
        "main.py": "eval(user_input)"
    })

    result = BanditScanner(
        runner=make_runner(
            results=[
                make_issue(),
                make_issue()
            ]
        )
    ).analyze(context)

    assert len(result.findings) == 1


def test_timeout_failure():

    context = make_context({
        "main.py": "pass"
    })

    runner = make_runner()

    runner.run.side_effect = BanditTimeoutError(
        "synthetic internal error"
    )

    result = BanditScanner(
        runner=runner
    ).analyze(context)

    assert result.status == AnalysisStatus.FAILED

    assert result.statistics.failed_files == 1

    assert result.warnings[0].code == "BANDIT_TIMEOUT"

    assert (
        "synthetic internal error"
        not in result.model_dump_json()
    )


def test_file_parse_failure():

    context = make_context({
        "main.py": "invalid python !!!"
    })

    runner = make_runner(
        errors=[
            {
                "filename": "source_00001.py",

                "reason": "syntax error"
            }
        ]
    )

    result = BanditScanner(
        runner=runner
    ).analyze(context)

    assert result.status == AnalysisStatus.FAILED

    assert result.statistics.failed_files == 1


def test_invalid_finding():

    context = make_context({
        "main.py": "pass"
    })

    runner = make_runner(
        results=[{"test_id": "invalid"}]
    )

    result = BanditScanner(
        runner=runner
    ).analyze(context)

    assert result.status == AnalysisStatus.PARTIAL

    assert result.findings == []


def test_truncated_tree():

    context = make_context(
        {"main.py": "pass"},

        truncated=True
    )

    result = BanditScanner(
        runner=make_runner()
    ).analyze(context)

    assert result.status == AnalysisStatus.PARTIAL

    assert result.tree_truncated is True


def test_real_scanner_integration():

    context = make_context({
        "main.py": "eval(user_input)"
    })

    result = BanditScanner().analyze(context)

    assert result.status == AnalysisStatus.SUCCESS

    assert any(
        finding.rule_id == "BANDIT-307"

        for finding in result.findings
    )