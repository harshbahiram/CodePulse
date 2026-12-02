from unittest.mock import Mock

import pytest

from app.analyzers.quality.code_quality_analyzer import (
    CodeQualityAnalyzer
)

from app.analyzers.python_ast_analyzer import (
    PythonASTAnalyzer
)

from app.rules.registry import RuleRegistry

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus
)

from app.schemas.repository_tree import (
    RepositoryTreeEntry
)

from app.schemas.repository_file import (
    RepositoryFileContent
)

from app.schemas.repository import (
    RepositorySnapshot
)

from app.schemas.repository_tree import (
    RepositoryTreeResponse,
    RepositoryTreeStatistics
)

from app.schemas.repository_file import (
    FileFilterResult
)

from test_rule_engine import (
    FindingRule,
    FailingRule
)

from app.schemas.rule_config import (
    RuleConfiguration
)


def make_context(files, truncated=False):

    context = Mock(spec=RepositoryContext)
    context.file_contents = {}
    entries = []

    for path, source in files.items():

        size = (
            len(source.encode("utf-8"))
            if source is not None
            else 100
        )

        entry = RepositoryTreeEntry(
            path=path,
            mode="100644",
            type="blob",
            sha="a" * 40,
            size=size
        )
        entries.append(entry)

        if source is not None:

            context.file_contents[path] = (
                RepositoryFileContent(
                    path=path,
                    sha="a" * 40,
                    commit_sha="b" * 40,
                    size=size,
                    content=source
                )
            )

    commit_sha = "b" * 40
    tree_sha = "c" * 40

    context.snapshot = RepositorySnapshot(
        repository={
            "id": 123,
            "name": "project",
            "full_name": "example/project",
            "description": "Test repository",
            "owner": {
                "login": "example",
                "avatar_url": "https://github.com/example.png",
                "html_url": "https://github.com/example",
                "type": "User"
            },
            "html_url": "https://github.com/example/project",
            "clone_url": "https://github.com/example/project.git",
            "private": False,
            "fork": False,
            "archived": False,
            "default_branch": "main",
            "language": "Python",
            "size": 100,
            "stargazers_count": 0,
            "forks_count": 0,
            "open_issues_count": 0,
            "created_at": "2025-01-01T10:00:00Z",
            "updated_at": "2025-01-01T10:00:00Z"
        },
        branch={
            "name": "main",
            "commit_sha": commit_sha,
            "protected": False
        },
        commit={
            "sha": commit_sha,
            "tree_sha": tree_sha,
            "message": "Test commit",
            "html_url": "https://github.com/example/project/commit/" + commit_sha
        }
    )

    context.tree = RepositoryTreeResponse(
        repository_full_name="example/project",
        branch="main",
        commit_sha=commit_sha,
        tree_sha=tree_sha,
        entries=entries,
        statistics=RepositoryTreeStatistics(
            total_entries=len(entries),
            total_files=len(entries),
            total_directories=0,
            total_symlinks=0,
            total_submodules=0,
            total_file_bytes=sum(
                entry.size or 0
                for entry in entries
            )
        ),
        truncated=truncated
    )

    context.filtered_files = FileFilterResult(
        selected_files=entries,
        skipped_files=[],
        total_selected=len(entries),
        total_skipped=0,
        total_selected_bytes=sum(
            entry.size or 0
            for entry in entries
        ),
        tree_truncated=truncated
    )
    context.languages = None

    return context


@pytest.fixture
def context():

    return make_context({
        "app/main.py": "x = 1\n",
        "app/utils.py": "y = 2\n"
    })


def make_analyzer(*rules):

    registry = RuleRegistry()

    for rule in rules:

        registry.register(rule)

    return CodeQualityAnalyzer(
        registry=registry
    )

def test_successful_analysis(context):

    analyzer = make_analyzer(
        FindingRule()
    )

    result = analyzer.analyze(context)

    assert result.status == AnalysisStatus.SUCCESS

    assert result.statistics.total_findings == 2

    assert result.statistics.analyzed_files == 2


def test_empty_registry(context):

    analyzer = CodeQualityAnalyzer(
        registry=RuleRegistry()
    )

    result = analyzer.analyze(context)

    assert result.status == AnalysisStatus.SKIPPED

    assert result.statistics.total_findings == 0


def test_failed_rule(context):

    analyzer = make_analyzer(
        FailingRule()
    )

    result = analyzer.analyze(context)

    assert result.status == AnalysisStatus.FAILED

    assert result.error_message is not None


def test_partial_analysis(context):

    analyzer = make_analyzer(
        FindingRule("CQ-001"),
        FailingRule("CQ-002")
    )

    result = analyzer.analyze(context)

    assert result.status == AnalysisStatus.PARTIAL

    assert result.statistics.failed_rules == 1


def test_missing_file_content():

    context = make_context({
        "main.py": "x = 1\n",
        "utils.py": None
    })

    analyzer = make_analyzer(
        FindingRule()
    )

    result = analyzer.analyze(context)

    assert result.status == AnalysisStatus.PARTIAL

    assert result.statistics.skipped_files == 1


def test_invalid_python():

    context = make_context({
        "main.py": "x = 1\n",
        "invalid.py": "def broken("
    })

    analyzer = make_analyzer(
        FindingRule()
    )

    result = analyzer.analyze(context)

    assert result.statistics.failed_files == 1

    assert result.status == AnalysisStatus.PARTIAL


def test_tree_truncated():

    context = make_context(
        {"main.py": "x = 1\n"},
        truncated=True
    )

    result = make_analyzer(
        FindingRule()
    ).analyze(context)

    assert result.tree_truncated

    assert result.status == AnalysisStatus.PARTIAL


def test_reuse_parsed_files(context):

    ast_report, parsed_files = (
        PythonASTAnalyzer().analyze_with_trees(
            context
        )
    )

    analyzer = make_analyzer(
        FindingRule()
    )

    analyzer.ast_analyzer = Mock()

    result = analyzer.analyze_parsed(
        ast_report,
        parsed_files
    )

    assert result.statistics.total_findings == 2

    analyzer.ast_analyzer.analyze_with_trees.assert_not_called()


def test_quality_file_limit(
    context,
    monkeypatch
):

    monkeypatch.setattr(
        "app.analyzers.quality.code_quality_analyzer."
        "MAX_QUALITY_ANALYZED_FILES",
        1
    )

    result = make_analyzer(
        FindingRule()
    ).analyze(context)

    assert result.statistics.analyzed_files == 1

    assert result.statistics.skipped_files == 1

    assert result.status == AnalysisStatus.PARTIAL


def test_severity_statistics(context):

    result = make_analyzer(
        FindingRule()
    ).analyze(context)

    assert result.statistics.severity_counts.low == 2

    assert result.statistics.severity_counts.total == 2


def test_affected_files(context):

    result = make_analyzer(
        FindingRule("CQ-001"),
        FindingRule("CQ-002")
    ).analyze(context)

    assert result.statistics.total_findings == 4

    assert result.statistics.affected_files == 2


def test_report_serialization(context):

    result = make_analyzer(
        FindingRule()
    ).analyze(context)

    data = result.model_dump(mode="json")

    assert data["status"] == "success"

    assert len(data["findings"]) == 2

    assert len(data["rule_results"]) == 1

def test_default_production_registry(context):

    analyzer = CodeQualityAnalyzer()

    result = analyzer.analyze(context)

    expected_rules = (
        analyzer.registry.total_rules
    )

    assert expected_rules >= 6

    assert result.statistics.total_rules == (
        expected_rules
    )

    assert result.statistics.successful_rules == (
        expected_rules
    )

    assert result.status == AnalysisStatus.SUCCESS


def test_default_analyzer_detects_complexity():

    lines = ["def process():"]

    for index in range(12):

        indent = "    " * (index + 1)

        lines.append(
            f"{indent}if condition_{index}:"
        )

    lines.append("    " * 13 + "pass")

    context = make_context({
        "app/main.py": "\n".join(lines)
    })

    result = CodeQualityAnalyzer(
        configuration=RuleConfiguration(
            enabled_rules={
                "CQ-001",
                "CQ-002"
            }
        )
    ).analyze(
        context
    )

    assert result.statistics.total_findings == 2

    assert result.statistics.affected_files == 1

    assert {
        finding.rule_id
        for finding in result.findings
    } == {
        "CQ-001",
        "CQ-002"
    }

def test_default_analyzer_detects_size():

    source = (
        "def process(a, b, c, d, e, f):\n"
        + "\n".join(
            ["    pass"] * 60
        )
    )

    context = make_context({
        "app/main.py": source
    })

    result = CodeQualityAnalyzer(
        configuration=RuleConfiguration(
            enabled_rules={
                "CQ-003",
                "CQ-004"
            }
        )
    ).analyze(context)

    assert result.statistics.total_findings == 2

    assert {
        finding.rule_id
        for finding in result.findings
    } == {
        "CQ-003",
        "CQ-004"
    }

def test_default_analyzer_quality_assessment():

    context = make_context({
        "main.py": (
            "def add(a, b):\n"
            "    return a + b"
        )
    })

    result = CodeQualityAnalyzer().analyze(
        context
    )

    assert result.metrics is not None

    assert result.metrics.total_functions == 1

    assert result.quality_assessment is not None

    assert result.quality_assessment.score == 100

    assert result.quality_assessment.grade.value == "A"