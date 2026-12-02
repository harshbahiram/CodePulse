import app.analyzers.quality.finding_collector as collector_module

from app.analyzers.quality.finding_collector import (
    FindingCollector,
    CollectionStatus
)

from app.schemas.finding import (
    Finding,
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence,
    FindingLocation
)


def make_finding(
    line=1,
    path="main.py",
    rule_id="CQ-001"
):

    return Finding(
        rule_id=rule_id,

        title="Test finding",

        description="Resource limit test",

        category=FindingCategory.CODE_QUALITY,

        finding_type=FindingType.CODE_SMELL,

        severity=FindingSeverity.MEDIUM,

        confidence=FindingConfidence.HIGH,

        location=FindingLocation(
            file_path=path,
            start_line=line
        ),

        recommendation="Review the finding"
    )

def test_global_finding_limit(monkeypatch):

    monkeypatch.setattr(
        collector_module,
        "MAX_TOTAL_FINDINGS",
        5
    )

    collector = FindingCollector()

    for index in range(10):

        collector.add(
            make_finding(line=index + 1)
        )

    assert collector.total_findings == 5

    assert collector.truncated


def test_per_file_finding_limit(monkeypatch):

    monkeypatch.setattr(
        collector_module,
        "MAX_FINDINGS_PER_FILE",
        3
    )

    collector = FindingCollector()

    for index in range(10):

        collector.add(
            make_finding(line=index + 1)
        )

    assert collector.total_findings == 3

    assert collector.truncated


def test_per_rule_finding_limit(monkeypatch):

    monkeypatch.setattr(
        collector_module,
        "MAX_FINDINGS_PER_RULE",
        4
    )

    collector = FindingCollector()

    for index in range(10):

        collector.add(
            make_finding(
                path=f"file_{index}.py"
            )
        )

    assert collector.total_findings == 4

    assert collector.truncated


def test_duplicate_finding_does_not_consume_limit(
    monkeypatch
):

    monkeypatch.setattr(
        collector_module,
        "MAX_TOTAL_FINDINGS",
        2
    )

    collector = FindingCollector()

    finding = make_finding()

    assert collector.add(finding) == (
        CollectionStatus.ACCEPTED
    )

    assert collector.add(finding) == (
        CollectionStatus.DUPLICATE
    )

    assert collector.add(
        make_finding(line=2)
    ) == CollectionStatus.ACCEPTED

    assert collector.total_findings == 2

    assert not collector.truncated

from app.parsers.python_parser import PythonASTParser

from app.metrics.duplication import DuplicationDetector

from app.analyzers.quality.code_quality_analyzer import (
    CodeQualityAnalyzer
)

from app.schemas.quality_metrics import QualityScoreStatus

import app.metrics.duplication as duplication_module

import app.analyzers.quality.code_quality_analyzer as analyzer_module

from test_code_quality_analyzer import make_context


def test_duplication_window_limit(monkeypatch):

    monkeypatch.setattr(
        duplication_module,
        "MAX_DUPLICATION_WINDOWS",
        2
    )

    source = "\n".join(
        f"value_{index} = {index}"
        for index in range(30)
    )

    parsed = PythonASTParser().parse(
        "main.py",
        source
    )

    result = DuplicationDetector().detect({
        parsed.path: parsed
    })

    assert result.metrics.analyzed_windows <= 2

    assert result.metrics.truncated


def test_quality_file_limit(monkeypatch):

    monkeypatch.setattr(
        analyzer_module,
        "MAX_QUALITY_ANALYZED_FILES",
        2
    )

    context = make_context({
        f"file_{index}.py": f"value = {index}"

        for index in range(5)
    })

    result = CodeQualityAnalyzer().analyze(
        context
    )

    assert result.statistics.analyzed_files == 2

    assert result.statistics.skipped_files == 3

    assert result.quality_assessment.status == (
        QualityScoreStatus.PROVISIONAL
    )


def test_truncated_findings_provisional_score(
    monkeypatch
):

    monkeypatch.setattr(
        collector_module,
        "MAX_TOTAL_FINDINGS",
        1
    )

    context = make_context({
        "main.py": (
            "import os\n"
            "import json\n"
            "value = 1\n"
        )
    })

    result = CodeQualityAnalyzer().analyze(
        context
    )

    assert result.findings_truncated

    assert len(result.findings) == 1

    assert result.quality_assessment.status == (
        QualityScoreStatus.PROVISIONAL
    )