from unittest.mock import Mock

import pytest

from app.api.routes.advice import AdviceRequests, get_provider, get_requests
from app.integrations.gemini import ProviderError
from app.main import app
from app.schemas.recommendation import FindingExplanation
from test_intelligence_integration import FILES, COMMIT_SHA, REPOSITORY_URL, api_client, github_client
from test_recommendation_schemas import example


@pytest.fixture
def generation(monkeypatch):
    monkeypatch.setitem(FILES, "app/job.py", "import time\nasync def job(): time.sleep(1)")
    provider = Mock()
    def generate(_, ctx, schema):
        data = example() | {"finding_fingerprint": ctx["fingerprint"]}
        return schema(**{k: v for k, v in data.items() if k in schema.model_fields})
    provider.generate.side_effect = generate
    state = AdviceRequests()
    app.dependency_overrides[get_provider] = lambda: provider
    app.dependency_overrides[get_requests] = lambda: state
    yield provider, state
    app.dependency_overrides.pop(get_provider)
    app.dependency_overrides.pop(get_requests)


@pytest.fixture
def payload(generation, api_client):
    body = {"repository_url": REPOSITORY_URL}
    report = api_client.post("/api/v1/repositories/performance", json=body).json()
    finding = next(f for f in report["analysis"]["findings"] if f["rule_id"] == "PERF-018")
    return body | {"commit_sha": COMMIT_SHA, "category": "performance",
                   "finding_fingerprint": finding["fingerprint"]}


@pytest.mark.parametrize("endpoint", ["explanation", "recommendation"])
def test_cached_and_regenerated_advice(generation, payload, api_client, endpoint):
    url = "/api/v1/repositories/ai/" + endpoint
    provider, _ = generation
    first = api_client.post(url, json=payload)
    assert first.status_code == 200, first.text
    assert first.json()["finding_fingerprint"] == payload["finding_fingerprint"]
    assert api_client.post(url, json=payload).json() == first.json()
    assert provider.generate.call_count == 1
    assert api_client.post(url, json=payload | {"regenerate": True}).status_code == 200
    assert provider.generate.call_count == 2


def test_error_responses(generation, payload, api_client):
    url = "/api/v1/repositories/ai/explanation"
    provider, _ = generation
    for change, status in [({"commit_sha": "0"*40}, 409), ({"category": "unknown"}, 422),
                           ({"finding_fingerprint": "0"*64}, 404)]:
        assert api_client.post(url, json=payload | change).status_code == status
    provider.generate.assert_not_called()
    provider.generate.side_effect = ProviderError("AI_TIMEOUT")
    assert api_client.post(url, json=payload).status_code == 504


def test_usage_limit(generation, payload, api_client):
    _, state = generation
    for _ in range(20):
        state.lookup(("fixture",), True)
    assert api_client.post("/api/v1/repositories/ai/explanation", json=payload).status_code == 429
