from time import perf_counter
from typing import Annotated

from app.schemas.static_report import ArchitectureRequest, RepositoryArchitectureReport, RepositoryPerformanceReport
from app.services.static_analysis_service import RepositoryStaticService

from fastapi import APIRouter, Depends

from app.api.dependencies import get_github_client

from app.integrations.github.client import GitHubClient

from app.schemas.repository import (
    RepositoryRequest,
    RepositoryResponse,
    RepositoryBranches,
    RepositorySnapshot
)

from app.schemas.repository_tree import (
    RepositoryTreeResponse
)

from app.schemas.repository_file import (
    RepositoryFilesResponse
)

from app.services.repository_service import RepositoryService
from app.services.repository_tree_service import RepositoryTreeService
from app.services.file_filter_service import FileFilterService
from app.services.intelligence_service import (
    RepositoryIntelligenceService
)

from app.schemas.intelligence_report import (
    RepositoryIntelligenceReport
)

from app.schemas.quality_report import (
    RepositoryQualityRequest,
    RepositoryQualityReport
)

from app.services.repository_quality_service import (
    RepositoryQualityService
)

from app.services.security_service import (
    RepositorySecurityService,
)

from app.schemas.security_report import (
    RepositorySecurityReport,
)

router = APIRouter(
    prefix="/repositories",
    tags=["Repositories"]
)


GitHubDependency = Annotated[
    GitHubClient,
    Depends(get_github_client)
]


@router.post(
    "/metadata",
    response_model=RepositoryResponse,
    summary="Retrieve repository metadata"
)
def get_repository_metadata(
    request: RepositoryRequest,
    client: GitHubDependency
):

    service = RepositoryService(client)

    return service.get_repository_details(
        str(request.repository_url)
    )


@router.post(
    "/branches",
    response_model=RepositoryBranches,
    summary="Retrieve repository branches"
)
def get_repository_branches(
    request: RepositoryRequest,
    client: GitHubDependency
):

    service = RepositoryService(client)

    return service.get_repository_branches(
        str(request.repository_url)
    )


@router.post(
    "/snapshot",
    response_model=RepositorySnapshot,
    summary="Retrieve repository snapshot"
)
def get_repository_snapshot(
    request: RepositoryRequest,
    client: GitHubDependency
):

    service = RepositoryService(client)

    return service.get_repository_snapshot(
        str(request.repository_url),
        request.branch
    )


@router.post(
    "/tree",
    response_model=RepositoryTreeResponse,
    summary="Retrieve repository file tree"
)
def get_repository_tree(
    request: RepositoryRequest,
    client: GitHubDependency
):

    repository_service = RepositoryService(client)

    tree_service = RepositoryTreeService(client)

    snapshot = repository_service.get_repository_snapshot(
        str(request.repository_url),
        request.branch
    )

    return tree_service.get_repository_tree(snapshot)


@router.post(
    "/files",
    response_model=RepositoryFilesResponse,
    summary="Retrieve filtered repository files"
)
def get_repository_files(
    request: RepositoryRequest,
    client: GitHubDependency
):

    repository_service = RepositoryService(client)

    tree_service = RepositoryTreeService(client)

    filter_service = FileFilterService()

    snapshot = repository_service.get_repository_snapshot(
        str(request.repository_url),
        request.branch
    )

    tree = tree_service.get_repository_tree(snapshot)

    filtered = filter_service.filter_repository_files(tree)

    return RepositoryFilesResponse(
        repository_full_name=tree.repository_full_name,
        branch=tree.branch,
        commit_sha=tree.commit_sha,
        tree_sha=tree.tree_sha,
        files=filtered
    )


@router.post(
    "/intelligence",
    response_model=RepositoryIntelligenceReport,
    summary="Analyze repository intelligence"
)
def analyze_repository_intelligence(
    request: RepositoryRequest,
    github_client: GitHubDependency
):

    service = RepositoryIntelligenceService(
        github_client
    )

    return service.analyze_repository(
        repository_url=str(
            request.repository_url
        ),

        branch=request.branch
    )

@router.post(
    "/quality",

    response_model=RepositoryQualityReport,

    summary="Analyze repository code quality",

    description=(
        "Analyze a public GitHub repository using "
        "static Python analysis rules, repository "
        "metrics and quality scoring."
    )
)
def analyze_repository_quality(
    request: RepositoryQualityRequest,

    github_client: GitHubClient = Depends(
        get_github_client
    )
) -> RepositoryQualityReport:

    service = RepositoryQualityService(
        github_client
    )

    return service.analyze_repository(
        repository_url=str(
            request.repository_url
        ),

        branch=request.branch
    )

@router.post(
    "/security",
    response_model=RepositorySecurityReport,
    summary="Analyze repository security",
    description=(
        "Analyze a public GitHub repository using custom "
        "AST security rules, secret detection, Bandit, "
        "and OSV dependency vulnerability scanning."
    ),
)
def analyze_repository_security(
    request: RepositoryRequest,
    github_client: GitHubClient = Depends(get_github_client),
) -> RepositorySecurityReport:

    service = RepositorySecurityService(
        github_client=github_client
    )

    return service.analyze_repository(
        repository_url=str(request.repository_url),
        branch=request.branch,
    )

@router.post("/architecture", response_model=RepositoryArchitectureReport,
             summary="Assess architecture at a repository commit")
def analyze_architecture(request: ArchitectureRequest, github_client: GitHubDependency):
    started = perf_counter()
    session = RepositoryStaticService(github_client).session(request)
    return session.architecture(request.layer_policy_enabled, started)


@router.post("/performance", response_model=RepositoryPerformanceReport,
             summary="Find potential static performance issues at a repository commit")
def analyze_performance(request: RepositoryRequest, github_client: GitHubDependency):
    started = perf_counter()
    session = RepositoryStaticService(github_client).session(request)
    return session.performance(started)
