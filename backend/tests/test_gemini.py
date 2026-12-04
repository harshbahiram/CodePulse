import json

import httpx
import pytest
from pydantic import BaseModel, SecretStr

from app.core.config import settings
from app.integrations.gemini import GeminiProvider, ProviderError


class Reply(BaseModel):
    explanation: str


def provider(handler, **overrides):
    cfg = settings.model_copy(update={"GEMINI_API_KEY": SecretStr("test-only"), **overrides})
    return GeminiProvider(cfg, transport=httpx.MockTransport(handler), sleep=lambda _: None)


def result(text):
    return {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": text}]}}]}


def test_structured_reply_and_retry():
    calls = []
    def handle(req):
        calls.append(req)
        if len(calls) == 1:
            return httpx.Response(429, headers={"retry-after": "0"})
        assert req.headers["x-goog-api-key"] == "test-only"
        assert "test-only" not in str(req.url)
        payload = json.loads(req.content)
        assert payload["systemInstruction"]["parts"][0]["text"] == "fixed"
        assert payload["generationConfig"]["responseMimeType"] == "application/json"
        return httpx.Response(200, json=result('{"explanation":"ok"}'))
    assert provider(handle).generate("fixed", {"source": "untrusted"}, Reply).explanation == "ok"
    assert len(calls) == 2


@pytest.mark.parametrize(("response", "error"), [
    (httpx.Response(403, text="private fixture"), "AI_REQUEST_REJECTED"),
    (httpx.Response(429, headers={"retry-after": "120"}), "AI_RATE_LIMIT"),
    (httpx.Response(200, json=result("no json")), "AI_INVALID_RESPONSE"),
    (httpx.Response(200, json=result("{}")), "AI_INVALID_RESPONSE"),
    (httpx.Response(200, content=b"x"*131073), "AI_RESPONSE_LIMIT"),
    (httpx.Response(502), "AI_UNAVAILABLE"),
])
def test_invalid_responses(response, error):
    with pytest.raises(ProviderError, match=error):
        provider(lambda _: response, GEMINI_RETRIES=0).generate("fixed", {}, Reply)


def test_timeout_and_disabled_provider():
    calls = []
    def timeout(req):
        calls.append(req)
        raise httpx.ReadTimeout("private fixture", request=req)
    with pytest.raises(ProviderError, match="AI_TIMEOUT"):
        provider(timeout).generate("fixed", {}, Reply)
    assert len(calls) == 2
    with pytest.raises(ProviderError, match="AI_UNCONFIGURED"):
        provider(timeout, GEMINI_API_KEY=None).generate("fixed", {}, Reply)
    with pytest.raises(ProviderError, match="AI_CONTEXT_LIMIT"):
        provider(timeout).generate("fixed", {"input": "x"*16385}, Reply)
    assert len(calls) == 2
