from collections.abc import Generator

from app.integrations.github.client import GitHubClient


def get_github_client() -> Generator[GitHubClient, None, None]:

    with GitHubClient() as client:
        yield client