from unittest.mock import Mock

from app.integrations.gemini import ProviderError
from app.schemas.recommendation import ExecutiveSummary
from app.services.executive_summary import summarize
from test_recommendation_context import finding


def test_summary_evidence_and_coverage():
    rows = [finding(f"f{i}.py", severity="high") for i in range(14)]
    rows.append(finding("audit.py", category="security"))
    provider = Mock()
    provider.generate.return_value = ExecutiveSummary(
        observations=[{"observation": "Review the reported concern",
                       "finding_fingerprints": [rows[-1].fingerprint]}],
        quick_wins=[], long_term_improvements=[], limitations=["No runtime measurements"])
    report = summarize(rows, {"security": "success"}, provider)
    assert report.generated_by == "gemini"
    assert report.finding_counts["security"] == 1
    assert report.severity_counts["high"] == 14
    assert len(provider.generate.call_args.args[1]["findings"]) == 12
    assert any("12 of 15" in s for s in report.summary.limitations)


def test_missing_evidence_or_provider_returns_scanner_observations():
    f = finding()
    provider = Mock()
    provider.generate.return_value = ExecutiveSummary(
        observations=[{"observation": "Wrong source", "finding_fingerprints": ["0"*64]}],
        quick_wins=[], long_term_improvements=[], limitations=["unknown"])
    report = summarize([f, f], {}, provider)
    assert report.provider_status == "AI_EVIDENCE_MISMATCH"
    assert report.summary.observations[0].finding_fingerprints == [f.fingerprint]
    provider.generate.side_effect = ProviderError("AI_UNAVAILABLE")
    assert summarize([f], {}, provider).generated_by == "scanner"


def test_empty_summary_never_calls_provider():
    provider = Mock()
    assert summarize([], {}, provider).summary.observations == []
    provider.generate.assert_not_called()
