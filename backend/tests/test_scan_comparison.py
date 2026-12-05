from app.services.scan_comparison import compare_findings
from test_recommendation_context import finding


def row(line, severity="low", path="app.py"):
    return finding(path, location={"file_path": path, "start_line": line, "symbol": "job"},
                   severity=severity).model_dump(mode="json")


def test_moved_location_and_severity():
    old, new = row(3), row(10, "high")
    result = compare_findings([old], [new], analyzed_paths={"app.py"}, complete_categories={"code_quality"})
    assert result["new"] == result["resolved"] == []
    assert result["persistent"] == [{"previous": old["fingerprint"], "current": new["fingerprint"],
                                     "line_changed": True, "previous_severity": "low", "current_severity": "high"}]


def test_missing_coverage_and_ambiguous_moves():
    a, b, c = row(1), row(2), row(3)
    result = compare_findings([a, b], [c], analyzed_paths={"app.py"}, complete_categories={"code_quality"})
    assert result["resolved"] == [] and len(result["unverified"]) == 2
    for paths, categories in [(set(), {"code_quality"}), ({"app.py"}, set())]:
        assert compare_findings([a], [], analyzed_paths=paths, complete_categories=categories)["unverified"] == [a["fingerprint"]]
    assert compare_findings([a], [], analyzed_paths={"app.py"}, complete_categories={"code_quality"})["resolved"] == [a["fingerprint"]]
