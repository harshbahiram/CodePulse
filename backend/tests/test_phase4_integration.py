from unittest.mock import Mock

from app.analyzers.quality.code_quality_analyzer import (
    CodeQualityAnalyzer
)

from app.parsers.python_parser import PythonASTParser

from app.rules.engine import RuleEngine

from app.rules.registry import RuleRegistry

from app.rules.base import (
    BaseRule,
    RuleMetadata
)

from app.rules.quality.default_registry import (
    create_default_quality_registry
)

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity
)

from app.schemas.intelligence import AnalysisStatus

from app.schemas.quality_metrics import (
    QualityScoreStatus
)

from app.schemas.rule_config import RuleConfiguration

from app.schemas.code_quality import RuleExecutionStatus

from test_code_quality_analyzer import make_context


def analyze(files, configuration=None):

    context = make_context(files)

    analyzer = CodeQualityAnalyzer(
        configuration=configuration
    )

    return analyzer.analyze(context)

def test_all_production_rules_registered():

    registry = create_default_quality_registry()

    expected = {
        f"CQ-{index:03d}"
        for index in range(1, 16)
    }

    actual = {
        rule.metadata.rule_id
        for rule in registry.get_all_rules()
    }

    assert registry.total_rules == 15

    assert actual == expected


def test_unique_rule_identifiers():

    registry = create_default_quality_registry()

    identifiers = [
        rule.metadata.rule_id
        for rule in registry.get_all_rules()
    ]

    assert len(identifiers) == len(set(identifiers))

def make_problematic_repository():

    complexity_source = "def complex_function(value):\n"

    for index in range(12):

        complexity_source += (
            "    " * (index + 1)
            + f"if value > {index}:\n"
        )

    complexity_source += (
        "    " * 13 + "return True\n"
    )

    complexity_source += "    return False\n"

    long_function = (
        "def long_function():\n"
        + "".join(
            f"    value_{index} = {index}\n"
            for index in range(60)
        )
    )

    large_class = (
        "class LargeService:\n"
        + "".join(
            f"    def method_{index}(self):\n"
            f"        return {index}\n\n"
            for index in range(110)
        )
    )

    duplicate_body = (
        "    data = read_data()\n"
        "    validate(data)\n"
        "    clean(data)\n"
        "    transform(data)\n"
        "    save(data)\n"
        "    log(data)\n"
    )

    return {
        "complexity.py": complexity_source,

        "long_function.py": long_function,

        "large_class.py": large_class,

        "parameters.py": (
            "def process(a, b, c, d, e, f):\n"
            "    return a\n"
        ),

        "duplicate_a.py": (
            "def first():\n"
            + duplicate_body
        ),

        "duplicate_b.py": (
            "def second():\n"
            + duplicate_body
        ),

        "unused.py": (
            "import os\n"
            "value = 1\n"
        ),

        "unreachable.py": (
            "def process():\n"
            "    return True\n"
            "    print('unreachable')\n"
        ),

        "mutable.py": (
            "def process(items=[]):\n"
            "    return items\n"
        ),

        "returns.py": (
            "def status(value):\n"
            + "".join(
                f"    if value == {index}:\n"
                f"        return {index}\n"
                for index in range(6)
            )
            + "    return None\n"
        ),

        "exceptions.py": (
            "try:\n"
            "    work()\n"
            "except:\n"
            "    pass\n\n"
            "try:\n"
            "    save()\n"
            "except Exception:\n"
            "    recover()\n"
        )
    }

def test_all_quality_rules_detect_issues():

    result = analyze(
        make_problematic_repository()
    )

    expected = {
        f"CQ-{index:03d}"
        for index in range(1, 16)
    }

    detected = {
        finding.rule_id
        for finding in result.findings
    }

    assert expected.issubset(detected), (
        f"Missing rules: {expected - detected}"
    )

    assert result.statistics.failed_rules == 0

    assert result.statistics.total_rules == 15

    assert result.metrics is not None

    assert result.quality_assessment is not None

def test_clean_repository():

    result = analyze({
        "calculator.py": (
            "def add(a, b):\n"
            "    return a + b\n"
        )
    })

    assert result.status == AnalysisStatus.SUCCESS

    assert result.findings == []

    assert result.statistics.successful_rules == 15

    assert result.quality_assessment.score == 100

    assert result.quality_assessment.grade.value == "A"

    assert result.quality_assessment.status == (
        QualityScoreStatus.COMPLETE
    )

def test_deterministic_findings():

    files = make_problematic_repository()

    first = analyze(files)

    second = analyze(files)

    assert [
        finding.model_dump()
        for finding in first.findings
    ] == [
        finding.model_dump()
        for finding in second.findings
    ]

    assert first.metrics == second.metrics

    assert (
        first.quality_assessment
        == second.quality_assessment
    )


def test_file_order_independence():

    files = make_problematic_repository()

    reversed_files = dict(
        reversed(list(files.items()))
    )

    first = analyze(files)

    second = analyze(reversed_files)

    assert [
        finding.fingerprint
        for finding in first.findings
    ] == [
        finding.fingerprint
        for finding in second.findings
    ]


def test_unique_fingerprints():

    result = analyze(
        make_problematic_repository()
    )

    fingerprints = [
        finding.fingerprint
        for finding in result.findings
    ]

    assert len(fingerprints) == len(
        set(fingerprints)
    )

def test_report_statistics_consistency():

    result = analyze(
        make_problematic_repository()
    )

    statistics = result.statistics

    assert statistics.total_findings == len(
        result.findings
    )

    assert statistics.total_rules == len(
        result.rule_results
    )

    assert (
        statistics.successful_rules
        + statistics.partial_rules
        + statistics.failed_rules
        + statistics.skipped_rules
        == statistics.total_rules
    )

    assert (
        statistics.analyzed_files
        + statistics.skipped_files
        + statistics.failed_files
        == statistics.total_candidate_files
    )


def test_quality_score_consistency():

    result = analyze(
        make_problematic_repository()
    )

    assessment = result.quality_assessment

    assert 0 <= assessment.score <= 100

    assert 0 <= assessment.analysis_coverage <= 100

    dimensions = assessment.dimensions

    expected = round(
        dimensions.complexity * 0.25
        + dimensions.maintainability * 0.25
        + dimensions.duplication * 0.20
        + dimensions.code_hygiene * 0.15
        + dimensions.error_handling * 0.15,
        2
    )

    assert assessment.score == expected


def test_report_serialization():

    result = analyze(
        make_problematic_repository()
    )

    serialized = result.model_dump_json()

    restored = type(result).model_validate_json(
        serialized
    )

    assert restored == result

def test_disabled_required_rule():

    result = analyze(
        {
            "main.py": "value = 1"
        },

        configuration=RuleConfiguration(
            disabled_rules={"CQ-001"}
        )
    )

    assert result.quality_assessment.status == (
        QualityScoreStatus.UNAVAILABLE
    )

    assert result.quality_assessment.score is None


def test_invalid_python_source():

    result = analyze({
        "valid.py": "value = 1",

        "invalid.py": "def broken("
    })

    assert result.status == AnalysisStatus.PARTIAL

    assert result.statistics.failed_files == 1

    assert result.statistics.analyzed_files == 1

    assert result.quality_assessment.status == (
        QualityScoreStatus.PROVISIONAL
    )


def test_empty_python_source():

    result = analyze({
        "empty.py": ""
    })

    assert result.quality_assessment.status == (
        QualityScoreStatus.UNAVAILABLE
    )

class FailingRule(BaseRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="CQ-999",

            name="Failing test rule",

            description="Tests rule failure isolation",

            category=FindingCategory.CODE_QUALITY,

            finding_type=FindingType.OTHER,

            default_severity=FindingSeverity.LOW
        )

    def analyze(self, context):

        raise RuntimeError(
            "Sensitive internal test error"
        )


def test_rule_failure_isolation():

    registry = create_default_quality_registry()

    registry.register(
        FailingRule()
    )

    parsed = PythonASTParser().parse(
        "main.py",

        "import os\nvalue = 1"
    )

    result = RuleEngine(registry).execute({
        parsed.path: parsed
    })

    failed_rule = next(
        rule
        for rule in result.rule_results
        if rule.rule_id == "CQ-999"
    )

    assert failed_rule.status == (
        RuleExecutionStatus.FAILED
    )

    assert any(
        finding.rule_id == "CQ-008"
        for finding in result.findings
    )

    assert all(
        "Sensitive internal test error"
        not in warning.message

        for warning in result.warnings
    )