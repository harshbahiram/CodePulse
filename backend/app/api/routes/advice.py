from collections import OrderedDict, deque
from threading import Lock
from time import monotonic
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from app.api.dependencies import get_github_client
from app.core.config import settings
from app.integrations.gemini import GeminiProvider, ProviderError
from app.schemas.recommendation import Fingerprint, FindingExplanation, FixRecommendation
from app.schemas.repository import RepositoryRequest
from app.services.executive_summary import SummaryReport
from app.services.repository_advice import EvidenceUnavailable, RepositoryAdvice, SnapshotChanged


router = APIRouter(prefix="/repositories/ai", tags=["Recommendations"])


class AdviceRequest(RepositoryRequest):
    commit_sha: str = Field(pattern=r"^[a-f0-9]{40}$")
    regenerate: bool = False


class FindingRequest(AdviceRequest):
    finding_fingerprint: Fingerprint
    category: Literal["code_quality", "architecture", "security", "performance"]


class AdviceRequests:
    """Bound API work and successful result retention per server process."""
    def __init__(self):
        self.lock = Lock()
        self.requests = deque()
        self.cache = OrderedDict()

    def lookup(self, key, regenerate):
        with self.lock:
            now = monotonic()
            while self.requests and self.requests[0] <= now - 60:
                self.requests.popleft()
            if not regenerate and key in self.cache:
                created, result = self.cache[key]
                if now - created < 600:
                    self.cache.move_to_end(key)
                    return result
                del self.cache[key]
            if len(self.requests) >= 20:
                raise HTTPException(429, "AI_REQUEST_LIMIT", headers={"Retry-After": "60"})
            self.requests.append(now)

    def save(self, key, result):
        with self.lock:
            self.cache[key] = (monotonic(), result)
            self.cache.move_to_end(key)
            while len(self.cache) > 128:
                self.cache.popitem(last=False)


requests = AdviceRequests()


def get_provider():
    return GeminiProvider(settings)


def get_requests():
    return requests


def run(request, kind, github, provider, state):
    key = (str(request.repository_url), request.branch, request.commit_sha, kind,
           getattr(request, "category", None), getattr(request, "finding_fingerprint", None),
           settings.GEMINI_MODEL)
    cached = state.lookup(key, request.regenerate)
    if cached is not None:
        return cached
    try:
        advice = RepositoryAdvice(github, request)
        if kind == "summary":
            result = advice.summary(provider)
        else:
            result = advice.finding(request, provider, explain=(kind == "explanation"))
    except SnapshotChanged:
        raise HTTPException(409, "REPOSITORY_SNAPSHOT_CHANGED") from None
    except KeyError:
        raise HTTPException(404, "FINDING_NOT_FOUND") from None
    except EvidenceUnavailable:
        raise HTTPException(503, "ANALYSIS_UNAVAILABLE") from None
    except ProviderError as exc:
        code = str(exc)
        status = {"AI_TIMEOUT": 504, "AI_RATE_LIMIT": 429, "AI_UNCONFIGURED": 503,
                  "AI_UNAVAILABLE": 503}.get(code, 502)
        raise HTTPException(status, code) from None
    if not getattr(result, "provider_status", None):
        state.save(key, result)
    return result


@router.post("/explanation", response_model=FindingExplanation)
def explain(request: FindingRequest, github=Depends(get_github_client),
            provider=Depends(get_provider), state=Depends(get_requests)):
    return run(request, "explanation", github, provider, state)


@router.post("/recommendation", response_model=FixRecommendation)
def recommend(request: FindingRequest, github=Depends(get_github_client),
              provider=Depends(get_provider), state=Depends(get_requests)):
    return run(request, "recommendation", github, provider, state)


@router.post("/summary", response_model=SummaryReport)
def summary(request: AdviceRequest, github=Depends(get_github_client),
            provider=Depends(get_provider), state=Depends(get_requests)):
    return run(request, "summary", github, provider, state)
