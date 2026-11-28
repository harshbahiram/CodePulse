from pathlib import PurePosixPath

from app.core.file_policy import (
    MAX_FILE_SIZE,
    MAX_TOTAL_FILE_SIZE,
    MAX_SELECTED_FILES,
    IGNORED_DIRECTORIES,
    SUPPORTED_EXTENSIONS,
    SUPPORTED_FILENAMES,
    SENSITIVE_EXTENSIONS,
    SENSITIVE_FILENAMES,
    PRIORITY_FILENAMES,
    PYTHON_EXTENSIONS,
    SOURCE_EXTENSIONS,
    CONFIG_EXTENSIONS,
    DOCUMENTATION_EXTENSIONS,
    TEST_DIRECTORIES
)

from app.schemas.repository_tree import (
    RepositoryTreeEntry,
    RepositoryTreeResponse
)

from app.schemas.repository_file import (
    FileSkipReason,
    SkippedFile,
    FileFilterResult
)


class FileFilterService:

    def get_file_priority(
        self,
        entry: RepositoryTreeEntry
    ) -> int:

        path = PurePosixPath(entry.path)

        filename = path.name.lower()

        extension = path.suffix.lower()

        directories = {
            part.lower()
            for part in path.parts[:-1]
        }

        # Priority 0: Dependency and project configuration
        if filename in PRIORITY_FILENAMES:
            return 0

        # Priority 4: Test files
        if (
            directories.intersection(TEST_DIRECTORIES)
            or filename.startswith("test_")
            or filename.endswith("_test.py")
        ):
            return 4

        # Priority 1: Python source code
        if extension in PYTHON_EXTENSIONS:
            return 1

        # Priority 2: Other source code
        if extension in SOURCE_EXTENSIONS:
            return 2

        # Priority 3: Infrastructure and configuration
        if (
            extension in CONFIG_EXTENSIONS
            or filename == "dockerfile"
            or filename.startswith("dockerfile.")
        ):
            return 3

        # Priority 5: Documentation
        if extension in DOCUMENTATION_EXTENSIONS:
            return 5

        # Priority 6: Remaining supported files
        return 6

    def get_skip_reason(
        self,
        entry: RepositoryTreeEntry
    ) -> FileSkipReason | None:

        if not entry.is_file:
            return FileSkipReason.NON_REGULAR_FILE

        path = PurePosixPath(entry.path)

        filename = path.name.lower()

        extension = path.suffix.lower()

        directories = [
            part.lower()
            for part in path.parts[:-1]
        ]

        if any(
            directory in IGNORED_DIRECTORIES
            for directory in directories
        ):
            return FileSkipReason.IGNORED_DIRECTORY

        if (
            filename in SENSITIVE_FILENAMES
            or extension in SENSITIVE_EXTENSIONS
            or (
                (
                    filename == ".env"
                    or filename.startswith(".env.")
                )
                and filename != ".env.example"
            )
        ):
            return FileSkipReason.SENSITIVE_FILE

        if (
            extension not in SUPPORTED_EXTENSIONS
            and filename not in SUPPORTED_FILENAMES
            and not filename.startswith("dockerfile.")
        ):
            return FileSkipReason.UNSUPPORTED_FILE

        if entry.size is None or entry.size > MAX_FILE_SIZE:
            return FileSkipReason.FILE_TOO_LARGE

        if entry.size == 0:
            return FileSkipReason.EMPTY_FILE

        return None

    def filter_repository_files(
        self,
        tree: RepositoryTreeResponse
    ) -> FileFilterResult:

        selected_files = []

        skipped_files = []

        total_bytes = 0

        for entry in sorted(
            tree.entries,
            key=lambda item: (
                self.get_file_priority(item),
                item.path
            )
        ):

            # Directories are not file candidates.
            if entry.is_directory:
                continue

            reason = self.get_skip_reason(entry)

            if reason is None:

                if len(selected_files) >= MAX_SELECTED_FILES:
                    reason = FileSkipReason.FILE_COUNT_LIMIT

                elif (
                    total_bytes + (entry.size or 0)
                    > MAX_TOTAL_FILE_SIZE
                ):
                    reason = FileSkipReason.TOTAL_SIZE_LIMIT

            if reason is not None:

                skipped_files.append(
                    SkippedFile(
                        path=entry.path,
                        reason=reason
                    )
                )

                continue

            selected_files.append(entry)

            total_bytes += entry.size or 0

        return FileFilterResult(
            selected_files=selected_files,
            skipped_files=skipped_files,
            total_selected=len(selected_files),
            total_skipped=len(skipped_files),
            total_selected_bytes=total_bytes,
            tree_truncated=tree.truncated
        )