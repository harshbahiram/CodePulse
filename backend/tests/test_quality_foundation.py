import pytest

from pydantic import ValidationError

from app.rules.base import (
    BaseRule,
    RuleMetadata,
    RuleContext
)

from app.parsers.python_parser import (
    PythonASTParser
)

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence,
    FindingLocation
)

from app.schemas.intelligence import (
    AnalysisStatus
)

from app.schemas.code_quality import (
    SeverityStatistics,
    CodeQualityStatistics,
    CodeQualityAnalysisResult,
    RuleExecutionResult,
    RuleExecutionStatus
)

from app.core.quality_policy import (
    MAX_CYCLOMATIC_COMPLEXITY,
    MAX_TOTAL_FINDINGS,
    MAX_FINDINGS_PER_FILE,
    MAX_FINDINGS_PER_RULE
)


class SampleRule(BaseRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="CQ-999",
            name="Sample rule",
            description="Test rule implementation",
            category=FindingCategory.CODE_QUALITY,
            finding_type=FindingType.CODE_SMELL,
            default_severity=FindingSeverity.LOW
        )

    def analyze(
        self,
        context: RuleContext
    ):

        return [
            self.create_finding(
                location=FindingLocation(
                    file_path=context.parsed_file.path,
                    start_line=1
                ),
                description="Sample finding",
                recommendation="Improve the code"
            )
        ]

@pytest.fixture
def rule():

    return SampleRule()


@pytest.fixture
def context():

    parsed = PythonASTParser().parse(
        "main.py",
        "x = 10\n"
    )

    return RuleContext(
        parsed_file=parsed
    )


def test_base_rule_is_abstract():

    with pytest.raises(TypeError):

        BaseRule()


def test_rule_metadata(rule):

    assert rule.metadata.rule_id == "CQ-999"

    assert rule.metadata.enabled


def test_rule_execution(rule, context):

    findings = rule.analyze(context)

    assert len(findings) == 1

    assert findings[0].rule_id == "CQ-999"


def test_rule_context_reuses_ast(context):

    assert context.parsed_file.path == "main.py"

    assert context.parsed_file.tree is not None


def test_default_severity(rule, context):

    finding = rule.analyze(context)[0]

    assert finding.severity == FindingSeverity.LOW


def test_default_confidence(rule, context):

    finding = rule.analyze(context)[0]

    assert finding.confidence == FindingConfidence.HIGH


def test_severity_override(rule):

    finding = rule.create_finding(
        location=FindingLocation(
            file_path="main.py",
            start_line=1
        ),
        description="Example issue",
        recommendation="Fix the issue",
        severity=FindingSeverity.HIGH
    )

    assert finding.severity == FindingSeverity.HIGH


def test_finding_metadata_reuse(rule, context):

    finding = rule.analyze(context)[0]

    assert finding.title == rule.metadata.name

    assert finding.category == rule.metadata.category

    assert finding.rule_version == rule.metadata.version

def test_severity_statistics():

    stats = SeverityStatistics(
        high=2,
        medium=3,
        low=1
    )

    assert stats.total == 6


def test_invalid_severity_statistics():

    with pytest.raises(ValidationError):

        SeverityStatistics(high=-1)


def test_inconsistent_finding_counts():

    with pytest.raises(ValidationError):

        CodeQualityStatistics(
            total_findings=5
        )


def test_inconsistent_rule_counts():

    with pytest.raises(ValidationError):

        CodeQualityStatistics(
            total_rules=2,
            successful_rules=1
        )


def test_inconsistent_file_counts():

    with pytest.raises(ValidationError):

        CodeQualityStatistics(
            total_candidate_files=5,
            analyzed_files=2
        )


def test_empty_quality_report():

    report = CodeQualityAnalysisResult(
        analyzer_name="code_quality_analyzer",
        status=AnalysisStatus.SUCCESS
    )

    assert report.statistics.total_findings == 0

    assert report.findings == []


def test_valid_quality_report(rule, context):

    findings = rule.analyze(context)

    report = CodeQualityAnalysisResult(
        analyzer_name="code_quality_analyzer",
        status=AnalysisStatus.SUCCESS,
        findings=findings,
        rule_results=[
            RuleExecutionResult(
                rule_id="CQ-999",
                rule_name="Sample rule",
                status=RuleExecutionStatus.SUCCESS,
                analyzed_files=1,
                failed_files=0,
                total_findings=1,
                duration_ms=1
            )
        ],
        statistics=CodeQualityStatistics(
            total_candidate_files=1,
            analyzed_files=1,
            total_rules=1,
            successful_rules=1,
            total_findings=1,
            affected_files=1,
            severity_counts=SeverityStatistics(
                low=1
            )
        )
    )

    assert report.statistics.total_findings == 1

    assert len(report.rule_results) == 1


def test_inconsistent_report_findings(
    rule,
    context
):

    with pytest.raises(ValidationError):

        CodeQualityAnalysisResult(
            analyzer_name="code_quality_analyzer",
            status=AnalysisStatus.SUCCESS,
            findings=rule.analyze(context)
        )


def test_rule_execution_result():

    result = RuleExecutionResult(
        rule_id="CQ-999",
        rule_name="Sample rule",
        status=RuleExecutionStatus.SUCCESS,
        analyzed_files=5,
        failed_files=0,
        total_findings=2,
        duration_ms=10
    )

    assert result.total_findings == 2


def test_quality_policy():

    assert MAX_CYCLOMATIC_COMPLEXITY > 0

    assert MAX_FINDINGS_PER_FILE > 0

    assert MAX_FINDINGS_PER_RULE > 0

    assert MAX_TOTAL_FINDINGS >= MAX_FINDINGS_PER_FILE

    assert MAX_TOTAL_FINDINGS >= MAX_FINDINGS_PER_RULE