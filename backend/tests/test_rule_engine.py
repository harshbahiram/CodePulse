import pytest

from app.rules.registry import RuleRegistry

from app.rules.engine import RuleEngine

from app.schemas.rule_config import RuleConfiguration

from app.schemas.finding import FindingLocation

from app.schemas.code_quality import (
    RuleExecutionStatus
)

from app.parsers.python_parser import (
    PythonASTParser
)

from test_rule_registry import SampleRule


class FindingRule(SampleRule):

    def analyze(self, context):

        return [
            self.create_finding(
                location=FindingLocation(
                    file_path=context.parsed_file.path,
                    start_line=1
                ),
                description="Example issue",
                recommendation="Improve the code"
            )
        ]


class FailingRule(SampleRule):

    def analyze(self, context):

        raise RuntimeError(
            "private-error-message"
        )


class DuplicateRule(FindingRule):

    def analyze(self, context):

        findings = super().analyze(context)

        return findings + findings


class InvalidRule(SampleRule):

    def analyze(self, context):

        return ["invalid finding"]


class PartialRule(FindingRule):

    def analyze(self, context):

        if context.parsed_file.path == "b.py":

            raise RuntimeError("File analysis failed")

        return super().analyze(context)


@pytest.fixture
def parsed_files():

    parser = PythonASTParser()

    return {
        "a.py": parser.parse(
            "a.py",
            "x = 1\n"
        ),
        "b.py": parser.parse(
            "b.py",
            "y = 2\n"
        )
    }


def execute_rules(
    rules,
    parsed_files,
    configuration=None
):

    registry = RuleRegistry()

    for rule in rules:

        registry.register(rule)

    engine = RuleEngine(
        registry,
        configuration
    )

    return engine.execute(parsed_files)

def test_successful_execution(parsed_files):

    result = execute_rules(
        [FindingRule()],
        parsed_files
    )

    assert len(result.findings) == 2

    assert result.rule_results[0].status == (
        RuleExecutionStatus.SUCCESS
    )


def test_rule_failure(parsed_files):

    result = execute_rules(
        [FailingRule()],
        parsed_files
    )

    assert result.rule_results[0].status == (
        RuleExecutionStatus.FAILED
    )

    assert len(result.findings) == 0


def test_failure_isolation(parsed_files):

    result = execute_rules(
        [
            FailingRule("CQ-001"),
            FindingRule("CQ-002")
        ],
        parsed_files
    )

    assert len(result.findings) == 2

    assert result.rule_results[0].status == (
        RuleExecutionStatus.FAILED
    )

    assert result.rule_results[1].status == (
        RuleExecutionStatus.SUCCESS
    )


def test_partial_rule(parsed_files):

    result = execute_rules(
        [PartialRule()],
        parsed_files
    )

    assert result.rule_results[0].status == (
        RuleExecutionStatus.PARTIAL
    )

    assert len(result.findings) == 1


def test_duplicate_findings(parsed_files):

    result = execute_rules(
        [DuplicateRule()],
        parsed_files
    )

    assert len(result.findings) == 2


def test_invalid_finding(parsed_files):

    result = execute_rules(
        [InvalidRule()],
        parsed_files
    )

    assert result.rule_results[0].status == (
        RuleExecutionStatus.FAILED
    )


def test_disabled_rule(parsed_files):

    result = execute_rules(
        [FindingRule()],
        parsed_files,
        RuleConfiguration(
            disabled_rules={"CQ-999"}
        )
    )

    assert result.rule_results[0].status == (
        RuleExecutionStatus.SKIPPED
    )

    assert result.findings == []


def test_no_parsed_files():

    result = execute_rules(
        [FindingRule()],
        {}
    )

    assert result.rule_results[0].status == (
        RuleExecutionStatus.SKIPPED
    )


def test_empty_registry(parsed_files):

    result = execute_rules(
        [],
        parsed_files
    )

    assert result.findings == []

    assert result.rule_results == []


def test_exception_message_sanitized(parsed_files):

    result = execute_rules(
        [FailingRule()],
        parsed_files
    )

    assert all(
        "private-error-message" not in warning.message
        for warning in result.warnings
    )


def test_finding_limit(
    parsed_files,
    monkeypatch
):

    monkeypatch.setattr(
        "app.analyzers.quality.finding_collector."
        "MAX_TOTAL_FINDINGS",
        1
    )

    result = execute_rules(
        [FindingRule()],
        parsed_files
    )

    assert result.findings_truncated

    assert len(result.findings) == 1

    assert result.rule_results[0].status == (
        RuleExecutionStatus.PARTIAL
    )


def test_warning_limit(
    parsed_files,
    monkeypatch
):

    monkeypatch.setattr(
        "app.rules.engine.MAX_RULE_WARNINGS",
        1
    )

    result = execute_rules(
        [FailingRule()],
        parsed_files
    )

    assert len(result.warnings) == 1

    assert result.warnings_truncated


def test_rule_statistics(parsed_files):

    result = execute_rules(
        [FindingRule()],
        parsed_files
    )

    rule = result.rule_results[0]

    assert rule.analyzed_files == 2

    assert rule.failed_files == 0

    assert rule.total_findings == 2

    assert rule.duration_ms >= 0


def test_analyzed_paths(parsed_files):

    result = execute_rules(
        [PartialRule()],
        parsed_files
    )

    assert result.analyzed_paths == {"a.py"}