import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.integrations.github.exceptions import (
    GitHubAPIError,
    GitHubAuthenticationError,
    GitHubRateLimitError,
    GitHubNotFoundError,
    GitHubPermissionError,
    GitHubConnectionError
)

from app.services.exceptions import (
    RepositoryServiceError,
    PrivateRepositoryError,
    BranchNotFoundError,
    InvalidBranchNameError,
    FileNotAllowedError,
    UnsupportedFileEncodingError
)

from app.utils.github_url import InvalidGitHubURLError


logger = logging.getLogger(__name__)


async def repository_exception_handler(
    request: Request,
    exc: Exception
) -> JSONResponse:

    if isinstance(exc, InvalidGitHubURLError):
        status_code = 422
        message = "Invalid GitHub repository URL"

    elif isinstance(exc, InvalidBranchNameError):
        status_code = 422
        message = "Invalid repository branch name"

    elif isinstance(exc, PrivateRepositoryError):
        status_code = 403
        message = "Private repositories are not supported"

    elif isinstance(exc, FileNotAllowedError):
        status_code = 403
        message = "File is not allowed"

    elif isinstance(exc, BranchNotFoundError):
        status_code = 404
        message = "Repository branch not found"

    elif isinstance(exc, GitHubNotFoundError):
        status_code = 404
        message = "GitHub resource not found"

    elif isinstance(exc, GitHubRateLimitError):
        status_code = 503
        message = "GitHub API rate limit exceeded. Try again later"

    elif isinstance(exc, GitHubConnectionError):
        status_code = 503
        message = "Unable to connect to GitHub API"

    elif isinstance(
        exc,
        (GitHubAuthenticationError, GitHubPermissionError)
    ):
        status_code = 502
        message = "GitHub API authentication or permission failure"

    elif isinstance(exc, UnsupportedFileEncodingError):
        status_code = 415
        message = "Unsupported file encoding"

    else:
        status_code = 502
        message = "Unable to process GitHub repository data"

    if status_code >= 500:
        logger.warning(
            "Repository request failed: %s",
            type(exc).__name__
        )

    return JSONResponse(
        status_code=status_code,
        content={
            "detail": message
        }
    )


def register_exception_handlers(app: FastAPI) -> None:

    app.add_exception_handler(
        GitHubAPIError,
        repository_exception_handler
    )

    app.add_exception_handler(
        RepositoryServiceError,
        repository_exception_handler
    )

    app.add_exception_handler(
        InvalidGitHubURLError,
        repository_exception_handler
    )