from app.rules.engine import RuleEngine

from app.rules.registry import RuleRegistry

from app.rules.quality.duplication_rule import (
    CodeDuplicationRule
)

from app.rules.quality.default_registry import (
    create_default_quality_registry
)

from app.schemas.rule_config import (
    RuleConfiguration
)

from app.schemas.code_quality import (
    RuleExecutionStatus
)

from app.schemas.intelligence import (
    AnalysisStatus
)

from app.analyzers.quality.code_quality_analyzer import (
    CodeQualityAnalyzer
)

from test_duplication_metrics import (
    BLOCK,
    make_files
)

from test_rule_engine import FindingRule

from test_code_quality_analyzer import make_context


class FailingRepositoryRule(CodeDuplicationRule):

    def analyze(self, context):

        raise RuntimeError(
            "private-error-message"
        )


class CountingRepositoryRule(CodeDuplicationRule):

    def __init__(self):

        super().__init__()

        self.calls = 0

    def analyze(self, context):

        self.calls += 1

        return super().analyze(context)


def execute(rule, configuration=None):

    registry = RuleRegistry()

    registry.register(rule)

    engine = RuleEngine(
        registry,
        configuration
    )

    return engine.execute(
        make_files({
            "a.py": BLOCK,
            "b.py": BLOCK
        })
    )

def test_repository_rule_execution():

    result = execute(
        CodeDuplicationRule()
    )

    assert len(result.findings) == 1

    assert result.rule_results[0].status == (
        RuleExecutionStatus.SUCCESS
    )


def test_repository_rule_runs_once():

    rule = CountingRepositoryRule()

    execute(rule)

    assert rule.calls == 1


def test_repository_rule_statistics():

    result = execute(
        CodeDuplicationRule()
    )

    execution = result.rule_results[0]

    assert execution.analyzed_files == 2

    assert execution.total_findings == 1

    assert execution.failed_files == 0


def test_repository_rule_disabled():

    result = execute(
        CodeDuplicationRule(),

        RuleConfiguration(
            disabled_rules={"CQ-007"}
        )
    )

    assert result.findings == []

    assert result.rule_results[0].status == (
        RuleExecutionStatus.SKIPPED
    )


def test_repository_rule_failure():

    result = execute(
        FailingRepositoryRule()
    )

    assert result.rule_results[0].status == (
        RuleExecutionStatus.FAILED
    )

    assert result.findings == []


def test_repository_error_sanitized():

    result = execute(
        FailingRepositoryRule()
    )

    assert all(
        "private-error-message"
        not in warning.message
        for warning in result.warnings
    )


def test_repository_failure_isolation():

    registry = RuleRegistry()

    registry.register(
        FailingRepositoryRule()
    )

    registry.register(
        FindingRule("CQ-999")
    )

    result = RuleEngine(registry).execute(
        make_files({
            "a.py": BLOCK,
            "b.py": BLOCK
        })
    )

    assert len(result.findings) == 2

    assert result.rule_results[0].status == (
        RuleExecutionStatus.FAILED
    )

    assert result.rule_results[1].status == (
        RuleExecutionStatus.SUCCESS
    )


def test_repository_rule_truncation(monkeypatch):

    monkeypatch.setattr(
        "app.metrics.duplication."
        "MAX_DUPLICATION_WINDOWS",
        1
    )

    result = execute(
        CodeDuplicationRule()
    )

    assert result.findings_truncated

    assert result.rule_results[0].status == (
        RuleExecutionStatus.PARTIAL
    )


def test_empty_repository():

    registry = RuleRegistry()

    registry.register(
        CodeDuplicationRule()
    )

    result = RuleEngine(registry).execute({})

    assert result.rule_results[0].status == (
        RuleExecutionStatus.SKIPPED
    )


def test_default_registry():

    registry = create_default_quality_registry()

    assert registry.total_rules >= 7

    assert isinstance(
        registry.get_rule("CQ-007"),
        CodeDuplicationRule
    )


def test_mixed_production_rules():

    result = RuleEngine(
        create_default_quality_registry()
    ).execute(
        make_files({
            "a.py": BLOCK,
            "b.py": BLOCK
        })
    )

    assert len(result.rule_results) == (
        create_default_quality_registry().total_rules
    )

    assert len(result.findings) == 1

    assert result.findings[0].rule_id == "CQ-007"


def test_affected_files_include_related_locations():

    context = make_context({
        "a.py": BLOCK,
        "b.py": BLOCK
    })

    result = CodeQualityAnalyzer().analyze(
        context
    )

    assert result.status == AnalysisStatus.SUCCESS

    assert result.statistics.total_findings == 1

    assert result.statistics.affected_files == 2


def test_analyzer_truncation_status(monkeypatch):

    monkeypatch.setattr(
        "app.metrics.duplication."
        "MAX_DUPLICATION_WINDOWS",
        1
    )

    context = make_context({
        "a.py": BLOCK,
        "b.py": BLOCK
    })

    result = CodeQualityAnalyzer().analyze(
        context
    )

    assert result.status == AnalysisStatus.PARTIAL

    assert result.findings_truncated