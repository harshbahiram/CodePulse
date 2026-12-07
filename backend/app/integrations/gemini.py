"""Opt-in structured text generation over the official Gemini REST endpoint."""
import json
import time
from typing import Protocol

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import Settings


class ProviderError(Exception):
    """Sanitized error code suitable for use by the recommendation service."""


class RecommendationProvider(Protocol):
    def generate[T: BaseModel](self, instruction: str, context: dict, schema: type[T]) -> T: ...


class GeminiProvider:
    def __init__(self, settings: Settings, *, transport=None, sleep=time.sleep):
        self.settings = settings
        self.transport = transport
        self.sleep = sleep

    def generate[T: BaseModel](self, instruction: str, context: dict, schema: type[T]) -> T:
        key = self.settings.GEMINI_API_KEY
        if not key or not key.get_secret_value():
            raise ProviderError("AI_UNCONFIGURED")
        evidence = json.dumps(context, ensure_ascii=False, allow_nan=False)
        if len(evidence.encode()) > 16384:
            raise ProviderError("AI_CONTEXT_LIMIT")
        url = ("https://generativelanguage.googleapis.com/v1beta/models/"
               f"{self.settings.GEMINI_MODEL}:generateContent")
        body = {
            "systemInstruction": {"parts": [{"text": instruction}]},
            "contents": [{"role": "user", "parts": [{"text": evidence}]}],
            "generationConfig": {"responseMimeType": "application/json",
                                 "responseJsonSchema": schema.model_json_schema(),
                                 "maxOutputTokens": 4096},
        }
        with httpx.Client(transport=self.transport, follow_redirects=False, proxy=self.settings.OUTBOUND_PROXY if self.transport is None else None,
                          timeout=self.settings.GEMINI_TIMEOUT, trust_env=False) as client:
            for attempt in range(self.settings.GEMINI_RETRIES + 1):
                delay = 0.25 * 2**attempt
                try:
                    with client.stream("POST", url, headers={"x-goog-api-key": key.get_secret_value()},
                                       json=body) as response:
                        if response.status_code == 200:
                            data = bytearray()
                            for part in response.iter_bytes(16384):
                                if len(data) + len(part) > 131072:
                                    raise ProviderError("AI_RESPONSE_LIMIT")
                                data.extend(part)
                            return self._decode(data, schema)
                        if response.status_code == 429:
                            error = "AI_RATE_LIMIT"
                            raw = response.headers.get("retry-after")
                            if raw:
                                if not raw.isascii() or not raw.isdigit() or len(raw) > 2 or int(raw) > 2:
                                    raise ProviderError(error)
                                delay = max(delay, int(raw))
                        elif response.status_code in {500, 502, 503, 504}:
                            error = "AI_UNAVAILABLE"
                        else:
                            raise ProviderError("AI_REQUEST_REJECTED")
                except httpx.TimeoutException:
                    error = "AI_TIMEOUT"
                except httpx.TransportError:
                    error = "AI_UNAVAILABLE"
                if attempt == self.settings.GEMINI_RETRIES:
                    raise ProviderError(error)
                self.sleep(delay)

    @staticmethod
    def _decode[T: BaseModel](data: bytes, schema: type[T]) -> T:
        try:
            candidate = json.loads(data)["candidates"][0]
            if candidate.get("finishReason") != "STOP":
                raise ProviderError("AI_INCOMPLETE_RESPONSE")
            parts = candidate["content"]["parts"]
            content = "".join(p["text"] for p in parts if not p.get("thought"))
            return schema.model_validate_json(content)
        except (ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, ValidationError):
            raise ProviderError("AI_INVALID_RESPONSE") from None
