from app.parsers.python_parser import (
    PythonASTParser
)

from app.rules.engine import RuleEngine

from app.rules.quality.default_registry import (
    create_default_quality_registry
)

from app.schemas.rule_config import (
    RuleConfiguration
)

from app.metrics.repository_metrics import (
    RepositoryMetricsCalculator
)

from app.metrics.quality_scoring import (
    QualityScoringEngine
)

from app.schemas.quality_metrics import (
    QualityScoreStatus
)


def analyze(source, configuration=None):

    parsed = PythonASTParser().parse(
        "main.py",
        source
    )

    parsed_files = {
        parsed.path: parsed
    }

    engine = RuleEngine(
        create_default_quality_registry(),

        configuration
    )

    result = engine.execute(
        parsed_files
    )

    metrics = RepositoryMetricsCalculator().calculate(
        parsed_files
    )

    assessment = QualityScoringEngine().calculate(
        metrics=metrics,

        findings=result.findings,

        rule_results=result.rule_results,

        candidate_files=1,

        findings_truncated=(
            result.findings_truncated
        )
    )

    return result, metrics, assessment


def test_clean_repository_assessment():

    result, metrics, assessment = analyze(
        "def add(a, b):\n"
        "    return a + b"
    )

    assert result.findings == []

    assert metrics.total_functions == 1

    assert assessment.score == 100

    assert assessment.status == (
        QualityScoreStatus.COMPLETE
    )


def test_problematic_repository_assessment():

    source = """
import os

def process(items=[]):
    try:
        work()
    except:
        pass
"""

    result, metrics, assessment = analyze(
        source
    )

    assert len(result.findings) == 4

    assert metrics.total_functions == 1

    assert assessment.score < 100

    assert assessment.dimensions.code_hygiene < 100

    assert assessment.dimensions.error_handling < 100


def test_disabled_rule_assessment():

    configuration = RuleConfiguration(
        disabled_rules={"CQ-007"}
    )

    _, _, assessment = analyze(
        "x = 1",

        configuration
    )

    assert assessment.status == (
        QualityScoreStatus.UNAVAILABLE
    )

    assert assessment.score is None


def test_empty_source_assessment():

    _, _, assessment = analyze("")

    assert assessment.status == (
        QualityScoreStatus.UNAVAILABLE
    )


def test_report_serialization():

    _, metrics, assessment = analyze(
        "def process():\n"
        "    return True"
    )

    metrics_data = metrics.model_dump(
        mode="json"
    )

    assessment_data = assessment.model_dump(
        mode="json"
    )

    assert metrics_data["total_functions"] == 1

    assert assessment_data["score"] == 100

    assert assessment_data["grade"] == "A"

    assert assessment_data["status"] == "complete"


def test_production_registry_count():

    result, _, _ = analyze("x = 1")

    assert len(result.rule_results) == 15