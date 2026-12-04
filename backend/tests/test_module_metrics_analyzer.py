import pytest

from app.analyzers.python_ast_analyzer import (
    PythonASTAnalyzer,
)

from app.analyzers.architecture.module_metrics_analyzer import (
    ModuleMetricsAnalyzer,
)

from app.schemas.architecture import (
    InternalDependencyEdge,
)

from app.schemas.intelligence import AnalysisStatus

from test_code_quality_analyzer import make_context


@pytest.fixture
def analyzer():
    return ModuleMetricsAnalyzer()


def run_analysis(
    analyzer,
    files,
    edges=None,
    **kwargs,
):
    context = make_context(files)

    ast_report, parsed_files = (
        PythonASTAnalyzer().analyze_with_trees(context)
    )

    return analyzer.analyze_parsed(
        ast_report,
        parsed_files,
        edges or [],
        **kwargs,
    )


def make_edge(source, target):
    return InternalDependencyEdge(
        source_path=source,
        target_path=target,
    )


def test_analyzer_name(analyzer):
    assert analyzer.name == "module_metrics_analyzer"


def test_basic_analysis(analyzer):
    result = run_analysis(
        analyzer,
        {
            "app/service.py": "def run(): pass",
            "app/database.py": "class Database: pass",
        },
        [
            make_edge(
                "app/service.py",
                "app/database.py",
            )
        ],
    )

    assert result.status == AnalysisStatus.SUCCESS
    assert result.statistics.analyzed_files == 2

    modules = {
        module.file_path: module
        for module in result.modules
    }

    assert (
        modules["app/service.py"]
        .coupling.efferent_coupling == 1
    )

    assert (
        modules["app/database.py"]
        .coupling.afferent_coupling == 1
    )


def test_high_outgoing_coupling(analyzer):
    files = {
        "app/service.py": "pass",
    }

    edges = []

    for index in range(10):
        path = f"app/dependency_{index}.py"

        files[path] = "pass"

        edges.append(
            make_edge("app/service.py", path)
        )

    result = run_analysis(
        analyzer,
        files,
        edges,
    )

    assert result.statistics.high_outgoing_modules == 1

    assert any(
        finding.rule_id == "ARCH-002"
        for finding in result.findings
    )


def test_high_incoming_coupling(analyzer):
    files = {
        "app/shared.py": "pass",
    }

    edges = []

    for index in range(15):
        path = f"app/module_{index}.py"

        files[path] = "pass"

        edges.append(
            make_edge(path, "app/shared.py")
        )

    result = run_analysis(
        analyzer,
        files,
        edges,
    )

    assert result.statistics.high_incoming_modules == 1

    assert any(
        finding.rule_id == "ARCH-003"
        for finding in result.findings
    )


def test_low_cohesion(analyzer):
    source = "\n".join(
        f"def function_{index}(): return {index}"
        for index in range(5)
    )

    result = run_analysis(
        analyzer,
        {"app/mixed.py": source},
    )

    assert result.statistics.low_cohesion_modules == 1

    assert any(
        finding.rule_id == "ARCH-004"
        for finding in result.findings
    )


def test_small_module_no_cohesion_finding(analyzer):
    result = run_analysis(
        analyzer,
        {
            "app/small.py": (
                "def first(): pass\n"
                "def second(): pass\n"
            )
        },
    )

    assert result.statistics.low_cohesion_modules == 0


def test_god_module(analyzer):
    source = "\n".join(
        f"def function_{index}(): return {index}"
        for index in range(25)
    )

    source += "\n" + "\n".join(
        "# padding"
        for _ in range(500)
    )

    result = run_analysis(
        analyzer,
        {"app/large.py": source},
    )

    assert result.statistics.god_modules == 1

    assert any(
        finding.rule_id == "ARCH-005"
        for finding in result.findings
    )


def test_large_module_alone_not_god_module(analyzer):
    source = "\n".join(
        "# comment"
        for _ in range(600)
    )

    result = run_analysis(
        analyzer,
        {"app/large.py": source},
    )

    assert result.statistics.god_modules == 0


@pytest.mark.parametrize(
    "path",
    [
        "tests/example.py",
        "app/test_users.py",
        "app/users_test.py",
        "app/migrations/001.py",
        "app/generated/example.py",
        "alembic/versions/example.py",
    ],
)
def test_excluded_modules(analyzer, path):
    result = run_analysis(
        analyzer,
        {path: "pass"},
    )

    assert result.modules == []


def test_empty_repository(analyzer):
    result = run_analysis(analyzer, {})

    assert result.status == AnalysisStatus.SKIPPED


def test_incomplete_graph(analyzer):
    result = run_analysis(
        analyzer,
        {"app/service.py": "pass"},
        dependency_graph_incomplete=True,
    )

    assert result.status == AnalysisStatus.PARTIAL
    assert result.dependency_graph_incomplete is True


def test_missing_dependency_endpoint(analyzer):
    result = run_analysis(
        analyzer,
        {"app/service.py": "pass"},
        [
            make_edge(
                "app/service.py",
                "app/missing.py",
            )
        ],
    )

    assert result.dependency_graph_incomplete is True


def test_invalid_python_file(analyzer):
    result = run_analysis(
        analyzer,
        {
            "app/valid.py": "pass",
            "app/invalid.py": "def broken(",
        },
    )

    assert result.status == AnalysisStatus.PARTIAL
    assert result.statistics.failed_files == 1


def test_file_limit(analyzer, monkeypatch):
    monkeypatch.setattr(
        "app.analyzers.architecture."
        "module_metrics_analyzer."
        "MAX_ARCHITECTURE_ANALYZED_FILES",
        1,
    )

    result = run_analysis(
        analyzer,
        {
            "app/a.py": "pass",
            "app/b.py": "pass",
        },
    )

    assert result.statistics.analyzed_files == 1
    assert result.analysis_limit_reached is True


def test_finding_limit(analyzer, monkeypatch):
    monkeypatch.setattr(
        "app.analyzers.architecture."
        "module_metrics_analyzer."
        "MAX_MODULE_METRIC_FINDINGS",
        0,
    )

    source = "\n".join(
        f"def function_{index}(): return {index}"
        for index in range(5)
    )

    result = run_analysis(
        analyzer,
        {"app/mixed.py": source},
    )

    assert result.findings == []
    assert result.findings_truncated is True
    assert result.statistics.low_cohesion_modules == 1


def test_serialization(analyzer):
    result = run_analysis(
        analyzer,
        {"app/service.py": "pass"},
    )

    data = result.model_dump(mode="json")

    assert data["statistics"]["analyzed_files"] == 1
    assert "coupling" in data["modules"][0]
    assert "cohesion" in data["modules"][0]


def test_deterministic_order(analyzer):
    result = run_analysis(
        analyzer,
        {
            "app/z.py": "pass",
            "app/a.py": "pass",
        },
    )

    paths = [
        module.file_path
        for module in result.modules
    ]

    assert paths == sorted(paths)