from unittest.mock import Mock

import pytest

from app.analyzers.python_ast_analyzer import PythonASTAnalyzer
from app.integrations.gemini import ProviderError
from app.schemas.scan import ScanOptions, ScanRequest
from app.services.scan_pipeline import ScanPipeline
from test_intelligence_integration import FILES, github_client, REPOSITORY_URL


@pytest.fixture
def source(monkeypatch):
    monkeypatch.setitem(FILES, "app/task.py", "import time\nasync def main(): time.sleep(1)")


def test_shared_pipeline(source, github_client, monkeypatch):
    calls = []
    original = PythonASTAnalyzer.analyze_with_trees
    def parse(self, context):
        calls.append(1)
        return original(self, context)
    monkeypatch.setattr(PythonASTAnalyzer, "analyze_with_trees", parse)
    provider = Mock()
    provider.generate.side_effect = ProviderError("AI_UNCONFIGURED")
    stages = []
    result = ScanPipeline(github_client, provider).run(ScanRequest(repository_url=REPOSITORY_URL,
        options=ScanOptions(include_ai=True)), lambda s, p: stages.append((s, p)))
    assert len(calls) == 1
    assert len([c for c in github_client.get.call_args_list if "/git/trees/" in c.args[0]]) == 1
    assert all(s.status.value != "failed" for s in result.sections.values())
    assert "PERF-018" in [f.rule_id for f in result.findings]
    assert result.status == "partial" and result.recommendations[0]["details"]["generated_by"] == "scanner"
    assert stages == sorted(stages, key=lambda s: s[1])
    assert result.sections["security"].assessment is not None


def test_selected_categories_and_limits(github_client):
    p = ScanPipeline(github_client, Mock())
    request = ScanRequest(repository_url=REPOSITORY_URL,
                          options=ScanOptions(categories=["performance"], max_files=1))
    result = p.run(request)
    assert list(result.sections) == ["performance"]
    assert result.retrieval["attempted_files"] == 1 and result.retrieval["limit_reached"]
    p.provider.generate.assert_not_called()


def test_independent_failure_and_sanitized_error(github_client, monkeypatch):
    from app.analyzers.quality.code_quality_analyzer import CodeQualityAnalyzer
    def fail(*args):
        raise RuntimeError("fixture-private-detail")
    monkeypatch.setattr(CodeQualityAnalyzer, "analyze_parsed", fail)
    request = ScanRequest(repository_url=REPOSITORY_URL,
                          options=ScanOptions(categories=["performance", "code_quality"]))
    result = ScanPipeline(github_client, Mock()).run(request)
    assert result.sections["code_quality"].details == {"error_code": "ANALYZER_FAILED"}
    assert result.sections["performance"].assessment
    assert result.status == "partial"
