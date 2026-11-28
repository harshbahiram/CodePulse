import base64
import hashlib

from unittest.mock import Mock

import pytest

from app.integrations.github.client import GitHubClient

from app.schemas.repository import RepositorySnapshot

from app.schemas.repository_tree import RepositoryTreeEntry

from app.services.file_content_service import FileContentService

from app.services.exceptions import (
    InvalidFileContentError,
    UnsupportedFileEncodingError,
    FileNotAllowedError
)


COMMIT_SHA = "a" * 40

TREE_SHA = "b" * 40


def calculate_blob_sha(content):

    header = (
        f"blob {len(content)}\0"
    ).encode("ascii")

    return hashlib.sha1(
        header + content,
        usedforsecurity=False
    ).hexdigest()


def make_blob(content):

    return {
        "sha": calculate_blob_sha(content),
        "size": len(content),
        "encoding": "base64",
        "content": base64.b64encode(
            content
        ).decode("ascii")
    }


def make_entry(content, path="main.py"):

    return RepositoryTreeEntry(
        path=path,
        mode="100644",
        type="blob",
        sha=calculate_blob_sha(content),
        size=len(content)
    )


@pytest.fixture
def github_client():
    return Mock(spec=GitHubClient)


@pytest.fixture
def service(github_client):
    return FileContentService(github_client)


@pytest.fixture
def snapshot():

    return RepositorySnapshot(
        repository={
            "id": 123,
            "name": "demo",
            "full_name": "test/demo",

            "owner": {
                "login": "test",
                "avatar_url": "https://github.com/test.png",
                "html_url": "https://github.com/test",
                "type": "User"
            },

            "html_url": "https://github.com/test/demo",
            "clone_url": "https://github.com/test/demo.git",

            "private": False,
            "fork": False,
            "archived": False,

            "default_branch": "main",
            "language": "Python",

            "size": 100,
            "stargazers_count": 0,
            "forks_count": 0,
            "open_issues_count": 0,

            "created_at": "2025-01-01T00:00:00Z",
            "updated_at": "2025-01-01T00:00:00Z"
        },

        branch={
            "name": "main",
            "commit_sha": COMMIT_SHA,
            "protected": False
        },

        commit={
            "sha": COMMIT_SHA,
            "tree_sha": TREE_SHA,
            "message": "Initial commit",
            "html_url": (
                f"https://github.com/test/demo/commit/{COMMIT_SHA}"
            )
        }
    )


def test_valid_file_content(
    service,
    github_client,
    snapshot
):

    content = b'print("Hello")'

    entry = make_entry(content)

    github_client.get.return_value = make_blob(content)

    result = service.get_file_content(snapshot, entry)

    assert result.content == 'print("Hello")'
    assert result.sha == entry.sha
    assert result.commit_sha == COMMIT_SHA
    assert result.size == len(content)

    github_client.get.assert_called_once_with(
        f"/repos/test/demo/git/blobs/{entry.sha}"
    )


def test_invalid_base64(
    service,
    github_client,
    snapshot
):

    content = b"hello"

    entry = make_entry(content)

    data = make_blob(content)

    data["content"] = "!!!!"

    github_client.get.return_value = data

    with pytest.raises(InvalidFileContentError):
        service.get_file_content(snapshot, entry)


def test_sha_mismatch(
    service,
    github_client,
    snapshot
):

    content = b"hello"

    entry = make_entry(content)

    data = make_blob(content)

    data["sha"] = "c" * 40

    github_client.get.return_value = data

    with pytest.raises(InvalidFileContentError):
        service.get_file_content(snapshot, entry)


def test_modified_content(
    service,
    github_client,
    snapshot
):

    content = b"hello"

    entry = make_entry(content)

    data = make_blob(content)

    data["content"] = base64.b64encode(
        b"world"
    ).decode("ascii")

    github_client.get.return_value = data

    with pytest.raises(InvalidFileContentError):
        service.get_file_content(snapshot, entry)


def test_size_mismatch(
    service,
    github_client,
    snapshot
):

    content = b"hello"

    entry = make_entry(content)

    data = make_blob(content)

    data["size"] = 100

    github_client.get.return_value = data

    with pytest.raises(InvalidFileContentError):
        service.get_file_content(snapshot, entry)


def test_binary_content(
    service,
    github_client,
    snapshot
):

    content = b"hello\x00world"

    entry = make_entry(content)

    github_client.get.return_value = make_blob(content)

    with pytest.raises(UnsupportedFileEncodingError):
        service.get_file_content(snapshot, entry)


def test_invalid_utf8(
    service,
    github_client,
    snapshot
):

    content = b"\xff\xfe\xfd"

    entry = make_entry(content)

    github_client.get.return_value = make_blob(content)

    with pytest.raises(UnsupportedFileEncodingError):
        service.get_file_content(snapshot, entry)


def test_utf8_bom(
    service,
    github_client,
    snapshot
):

    content = b"\xef\xbb\xbfhello"

    entry = make_entry(content)

    github_client.get.return_value = make_blob(content)

    result = service.get_file_content(snapshot, entry)

    assert result.content == "hello"


def test_sensitive_file_rejection(
    service,
    github_client,
    snapshot
):

    entry = make_entry(
        b"SECRET=value",
        path=".env"
    )

    with pytest.raises(FileNotAllowedError):
        service.get_file_content(snapshot, entry)

    github_client.get.assert_not_called()


def test_unsupported_encoding(
    service,
    github_client,
    snapshot
):

    content = b"hello"

    entry = make_entry(content)

    data = make_blob(content)

    data["encoding"] = "unknown"

    github_client.get.return_value = data

    with pytest.raises(UnsupportedFileEncodingError):
        service.get_file_content(snapshot, entry)


def test_invalid_blob_response(
    service,
    github_client,
    snapshot
):

    entry = make_entry(b"hello")

    github_client.get.return_value = []

    with pytest.raises(InvalidFileContentError):
        service.get_file_content(snapshot, entry)