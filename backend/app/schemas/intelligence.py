from enum import Enum

from pydantic import BaseModel, Field, model_validator

from app.schemas.repository import (
    RepositorySnapshot,
    RepositoryLanguages
)

from app.schemas.repository_tree import (
    RepositoryTreeResponse
)

from app.schemas.repository_file import (
    FileFilterResult,
    RepositoryFileContent
)


class AnalysisStatus(str, Enum):

    SUCCESS = "success"

    PARTIAL = "partial"

    FAILED = "failed"

    SKIPPED = "skipped"


class AnalysisWarning(BaseModel):

    code: str = Field(min_length=1)

    message: str = Field(min_length=1)

    file_path: str | None = None


class RepositoryContext(BaseModel):

    snapshot: RepositorySnapshot

    tree: RepositoryTreeResponse

    filtered_files: FileFilterResult

    languages: RepositoryLanguages | None = None

    file_contents: dict[str, RepositoryFileContent] = Field(
        default_factory=dict
    )

    @model_validator(mode="after")
    def validate_context(self):

        if self.snapshot.repository.private:
            raise ValueError(
                "Private repositories are not supported"
            )

        if (
            self.snapshot.repository.full_name
            != self.tree.repository_full_name
        ):
            raise ValueError(
                "Repository name mismatch"
            )

        if self.snapshot.branch.name != self.tree.branch:
            raise ValueError(
                "Repository branch mismatch"
            )

        if self.snapshot.commit.sha != self.tree.commit_sha:
            raise ValueError(
                "Repository commit SHA mismatch"
            )

        if self.snapshot.commit.tree_sha != self.tree.tree_sha:
            raise ValueError(
                "Repository tree SHA mismatch"
            )

        if self.tree.truncated != self.filtered_files.tree_truncated:
            raise ValueError(
                "Tree truncation status mismatch"
            )

        tree_entries = {
            entry.path: entry
            for entry in self.tree.entries
        }

        selected_entries = {
            entry.path: entry
            for entry in self.filtered_files.selected_files
        }

        if len(tree_entries) != len(self.tree.entries):
            raise ValueError(
                "Duplicate repository tree paths"
            )

        if len(selected_entries) != len(
            self.filtered_files.selected_files
        ):
            raise ValueError(
                "Duplicate selected file paths"
            )

        for path, entry in selected_entries.items():

            if tree_entries.get(path) != entry:
                raise ValueError(
                    "Selected file does not belong to repository tree"
                )

            if not entry.is_file:
                raise ValueError(
                    "Selected entry must be a regular file"
                )

        for path, content in self.file_contents.items():

            entry = selected_entries.get(path)

            if entry is None:
                raise ValueError(
                    "File content does not belong to selected files"
                )

            if content.path != path:
                raise ValueError(
                    "File content path mismatch"
                )

            if content.sha != entry.sha:
                raise ValueError(
                    "File content SHA mismatch"
                )

            if content.size != entry.size:
                raise ValueError(
                    "File content size mismatch"
                )

            if content.commit_sha != self.snapshot.commit.sha:
                raise ValueError(
                    "File content commit SHA mismatch"
                )

        return self


class AnalyzerResult(BaseModel):

    analyzer_name: str = Field(min_length=1)

    status: AnalysisStatus

    warnings: list[AnalysisWarning] = Field(
        default_factory=list
    )

    error_message: str | None = None

    @model_validator(mode="after")
    def validate_status(self):

        if (
            self.status == AnalysisStatus.FAILED
            and not self.error_message
        ):
            raise ValueError(
                "Failed analysis requires an error message"
            )

        if (
            self.status != AnalysisStatus.FAILED
            and self.error_message is not None
        ):
            raise ValueError(
                "Only failed analysis can contain an error message"
            )

        return self