import pytest

from app.analyzers.python_ast_analyzer import PythonASTAnalyzer
from app.analyzers.dependency_graph_analyzer import DependencyGraphAnalyzer
from app.schemas.repository_file import SkippedFile
from app.services.repository_context_service import ContextBuildResult
from app.services.static_analysis_service import StaticAnalysisSession
from test_code_quality_analyzer import make_context
from test_security_service import make_retrieval


def session(files, truncated=False, oversized=False):
    context = make_context(files, truncated)
    if oversized:
        context.filtered_files.skipped_files.append(SkippedFile(path="huge.py", reason="file_too_large"))
    return StaticAnalysisSession(ContextBuildResult(context, make_retrieval(len(files)), []))


@pytest.mark.parametrize("files", [{}, {"web.js": "export default 1"}, {"bad.py": "def :"}])
def test_no_usable_python(files):
    scan = session(files)
    for report in [scan.architecture(True), scan.performance()]:
        assert report.assessment.status.value == "unavailable"
        assert report.assessment.score is None
        assert report.status.value == ("failed" if "bad.py" in files else "skipped")


@pytest.mark.parametrize(("truncated", "oversized", "reason"), [
    (True, False, "TREE_TRUNCATED"), (False, True, "PYTHON_FILES_EXCLUDED_BY_LIMIT"),
])
def test_external_limits(truncated, oversized, reason):
    scan = session({"app/main.py": "x = 1"}, truncated, oversized)
    for report in [scan.architecture(True), scan.performance()]:
        assert report.assessment.status.value == "provisional"
        assert reason in report.assessment.coverage_reasons
        assert report.assessment.score is None


def test_shared_parse_and_determinism(monkeypatch):
    original = PythonASTAnalyzer.analyze_with_trees
    calls = []
    def count(self, context):
        calls.append(1)
        return original(self, context)
    monkeypatch.setattr(PythonASTAnalyzer, "analyze_with_trees", count)
    scan = session({"a.py": "import b\nimport time\nasync def job(): time.sleep(1)",
                    "b.py": "import a"})
    architecture = scan.architecture(True)
    assert [f.rule_id for f in architecture.findings].count("ARCH-006") == 1
    first = scan.performance()
    assert first.assessment.status.value == "complete"
    assert [f.rule_id for f in first.analysis.findings] == ["PERF-018"]
    assert first.assessment == scan.performance().assessment
    assert len(calls) == 1


def test_graph_failure_keeps_independent_results(monkeypatch):
    def fail(*args):
        raise RuntimeError("fixture-private-detail")
    monkeypatch.setattr(DependencyGraphAnalyzer, "analyze_symbols", fail)
    scan = session({"a.py": "def run(): return 1"})
    report = scan.architecture(True)
    assert report.modules and report.layers
    assert report.cycles is None
    assert report.assessment.status.value == "provisional"
    assert "GRAPH_FAILED" in report.assessment.coverage_reasons
    assert "fixture-private-detail" not in report.model_dump_json()
    assert scan.performance().assessment.status.value == "complete"
