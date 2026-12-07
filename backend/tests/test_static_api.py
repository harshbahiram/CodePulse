import pytest

from test_intelligence_integration import api_client, github_client, REPOSITORY_URL, COMMIT_SHA


@pytest.mark.parametrize("kind", ["architecture", "performance"])
def test_commit_pinned_report(api_client, github_client, kind):
    response = api_client.post(f"/api/v1/repositories/{kind}", json={"repository_url": REPOSITORY_URL})
    assert response.status_code == 200, response.text
    report = response.json()
    assert report["snapshot"]["commit"]["sha"] == COMMIT_SHA
    assert report["duration_ms"] >= 0
    assert report["assessment"]["analyzed_files"] >= 2
    assert "private-test-secret" not in response.text
    calls = [c.args[0] for c in github_client.get.call_args_list]
    assert len([p for p in calls if "/git/trees/" in p]) == 1
    if kind == "architecture":
        assert report["modules"] and report["cycles"]
        assert report["violations"]["policy_enabled"] is False
        assert any(e["source_path"] == "app/main.py" and e["target_path"] == "app/utils.py"
                   for e in report["edges"])
    else:
        assert report["analysis"]["enabled_rules"] == 23
        # The shared fixture's empty __init__.py is filtered before parsing.
        assert report["analysis"]["statistics"]["skipped_files"] == 1
        assert report["assessment"]["status"] == "provisional"
        assert report["assessment"]["score"] is None
        assert "AST_INCOMPLETE" in report["assessment"]["coverage_reasons"]


@pytest.mark.parametrize("kind", ["architecture", "performance"])
def test_invalid_repository(api_client, github_client, kind):
    response = api_client.post(f"/api/v1/repositories/{kind}", json={"repository_url": "file:///tmp"})
    assert response.status_code == 422
    github_client.get.assert_not_called()
