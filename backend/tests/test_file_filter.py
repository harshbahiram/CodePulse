import pytest

from app.core.file_policy import MAX_FILE_SIZE

from app.schemas.repository_tree import (
    RepositoryTreeEntry,
    RepositoryTreeResponse
)

from app.schemas.repository_file import FileSkipReason

from app.services.file_filter_service import FileFilterService


def make_entry(
    path,
    size=100,
    mode="100644",
    object_type="blob"
):

    return RepositoryTreeEntry(
        path=path,
        mode=mode,
        type=object_type,
        sha="a" * 40,
        size=size
    )


@pytest.fixture
def service():
    return FileFilterService()


@pytest.mark.parametrize(
    "path",
    [
        "main.py",
        "src/App.jsx",
        "config.yaml",
        "Dockerfile",
        "Dockerfile.dev",
        "requirements.txt",
        "README.md",
        ".env.example"
    ]
)
def test_supported_files(service, path):

    entry = make_entry(path)

    assert service.get_skip_reason(entry) is None


@pytest.mark.parametrize(
    "path",
    [
        "node_modules/package/index.js",
        ".venv/lib/main.py",
        "build/output.js",
        "src/__pycache__/main.py"
    ]
)
def test_ignored_directories(service, path):

    entry = make_entry(path)

    assert service.get_skip_reason(entry) == (
        FileSkipReason.IGNORED_DIRECTORY
    )


@pytest.mark.parametrize(
    "path",
    [
        ".env",
        ".env.local",
        "config/credentials.json",
        "private.pem",
        "id_rsa",
        ".npmrc"
    ]
)
def test_sensitive_files(service, path):

    entry = make_entry(path)

    assert service.get_skip_reason(entry) == (
        FileSkipReason.SENSITIVE_FILE
    )


@pytest.mark.parametrize(
    "path",
    [
        "image.png",
        "archive.zip",
        "application.exe",
        "video.mp4"
    ]
)
def test_unsupported_files(service, path):

    entry = make_entry(path)

    assert service.get_skip_reason(entry) == (
        FileSkipReason.UNSUPPORTED_FILE
    )


def test_oversized_file(service):

    entry = make_entry(
        "large.py",
        size=MAX_FILE_SIZE + 1
    )

    assert service.get_skip_reason(entry) == (
        FileSkipReason.FILE_TOO_LARGE
    )


def test_empty_file(service):

    entry = make_entry(
        "empty.py",
        size=0
    )

    assert service.get_skip_reason(entry) == (
        FileSkipReason.EMPTY_FILE
    )


def test_symlink(service):

    entry = make_entry(
        "link.py",
        mode="120000"
    )

    assert service.get_skip_reason(entry) == (
        FileSkipReason.NON_REGULAR_FILE
    )


def test_submodule(service):

    entry = make_entry(
        "external",
        size=None,
        mode="160000",
        object_type="commit"
    )

    assert service.get_skip_reason(entry) == (
        FileSkipReason.NON_REGULAR_FILE
    )


def make_tree(entries, truncated=False):

    return RepositoryTreeResponse(
        repository_full_name="test/demo",
        branch="main",
        commit_sha="b" * 40,
        tree_sha="c" * 40,
        entries=entries,
        statistics={
            "total_entries": len(entries),
            "total_files": sum(
                entry.is_file for entry in entries
            ),
            "total_directories": sum(
                entry.is_directory for entry in entries
            ),
            "total_symlinks": sum(
                entry.is_symlink for entry in entries
            ),
            "total_submodules": sum(
                entry.is_submodule for entry in entries
            ),
            "total_file_bytes": sum(
                entry.size or 0
                for entry in entries
                if entry.is_file
            )
        },
        truncated=truncated
    )


def test_filter_repository(service):

    tree = make_tree([
        make_entry("main.py"),
        make_entry("README.md"),
        make_entry(".env"),
        make_entry("logo.png")
    ])

    result = service.filter_repository_files(tree)

    assert result.total_selected == 2
    assert result.total_skipped == 2
    assert result.total_selected_bytes == 200


def test_file_count_limit(service, monkeypatch):

    monkeypatch.setattr(
        "app.services.file_filter_service.MAX_SELECTED_FILES",
        2
    )

    tree = make_tree([
        make_entry("a.py"),
        make_entry("b.py"),
        make_entry("c.py")
    ])

    result = service.filter_repository_files(tree)

    assert result.total_selected == 2

    assert result.skipped_files[0].reason == (
        FileSkipReason.FILE_COUNT_LIMIT
    )


def test_total_size_limit(service, monkeypatch):

    monkeypatch.setattr(
        "app.services.file_filter_service.MAX_TOTAL_FILE_SIZE",
        150
    )

    tree = make_tree([
        make_entry("a.py", size=100),
        make_entry("b.py", size=100)
    ])

    result = service.filter_repository_files(tree)

    assert result.total_selected == 1

    assert result.skipped_files[0].reason == (
        FileSkipReason.TOTAL_SIZE_LIMIT
    )


def test_truncated_tree_status(service):

    tree = make_tree(
        [make_entry("main.py")],
        truncated=True
    )

    result = service.filter_repository_files(tree)

    assert result.tree_truncated is True


def test_python_source_priority(service, monkeypatch):

    monkeypatch.setattr(
        "app.services.file_filter_service.MAX_SELECTED_FILES",
        2
    )

    tree = make_tree([
        make_entry("docs/about.md"),
        make_entry("docs/guide.md"),
        make_entry("src/main.py"),
        make_entry("src/auth.py")
    ])

    result = service.filter_repository_files(tree)

    selected_paths = [
        entry.path
        for entry in result.selected_files
    ]

    assert selected_paths == [
        "src/auth.py",
        "src/main.py"
    ]


def test_dependency_file_priority(service, monkeypatch):

    monkeypatch.setattr(
        "app.services.file_filter_service.MAX_SELECTED_FILES",
        1
    )

    tree = make_tree([
        make_entry("main.py"),
        make_entry("requirements.txt"),
        make_entry("README.md")
    ])

    result = service.filter_repository_files(tree)

    assert result.selected_files[0].path == (
        "requirements.txt"
    )


def test_application_source_before_tests(
    service,
    monkeypatch
):

    monkeypatch.setattr(
        "app.services.file_filter_service.MAX_SELECTED_FILES",
        1
    )

    tree = make_tree([
        make_entry("tests/test_main.py"),
        make_entry("src/main.py")
    ])

    result = service.filter_repository_files(tree)

    assert result.selected_files[0].path == "src/main.py"


def test_priority_does_not_bypass_security_policy(service):

    tree = make_tree([
        make_entry(".venv/main.py"),
        make_entry(".env"),
        make_entry("src/main.py")
    ])

    result = service.filter_repository_files(tree)

    assert result.total_selected == 1
    assert result.total_skipped == 2
    assert result.selected_files[0].path == "src/main.py"