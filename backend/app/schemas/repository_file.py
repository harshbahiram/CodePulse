from enum import Enum
from pydantic import BaseModel, Field

from app.schemas.repository_tree import RepositoryTreeEntry


class FileSkipReason(str, Enum):

    NON_REGULAR_FILE = "non_regular_file"

    IGNORED_DIRECTORY = "ignored_directory"

    SENSITIVE_FILE = "sensitive_file"

    UNSUPPORTED_FILE = "unsupported_file"

    FILE_TOO_LARGE = "file_too_large"

    EMPTY_FILE = "empty_file"

    FILE_COUNT_LIMIT = "file_count_limit"

    TOTAL_SIZE_LIMIT = "total_size_limit"


class SkippedFile(BaseModel):

    path: str

    reason: FileSkipReason


class FileFilterResult(BaseModel):

    selected_files: list[RepositoryTreeEntry]

    skipped_files: list[SkippedFile]

    total_selected: int = Field(ge=0)

    total_skipped: int = Field(ge=0)

    total_selected_bytes: int = Field(ge=0)

    tree_truncated: bool


class RepositoryFileContent(BaseModel):

    path: str

    sha: str = Field(
        pattern=r"^[a-fA-F0-9]{40}$"
    )

    commit_sha: str = Field(
        pattern=r"^[a-fA-F0-9]{40}$"
    )

    size: int = Field(ge=0)

    encoding: str = "utf-8"

    content: str


class RepositoryFilesResponse(BaseModel):

    repository_full_name: str

    branch: str

    commit_sha: str = Field(
        pattern=r"^[a-fA-F0-9]{40}$"
    )

    tree_sha: str = Field(
        pattern=r"^[a-fA-F0-9]{40}$"
    )

    files: FileFilterResult