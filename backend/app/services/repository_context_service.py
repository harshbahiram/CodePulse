from dataclasses import dataclass
from pathlib import PurePosixPath

from app.integrations.github.client import (
    GitHubClient
)

from app.integrations.github.exceptions import (
    GitHubAPIError,
    GitHubRateLimitError,
    GitHubAuthenticationError
)

from app.services.repository_service import (
    RepositoryService
)

from app.services.repository_tree_service import (
    RepositoryTreeService
)

from app.services.file_filter_service import (
    FileFilterService
)

from app.services.file_content_service import (
    FileContentService
)

from app.services.exceptions import (
    FileContentError
)

from app.core.dependency_policy import (
    detect_manifest_type
)

from app.core.intelligence_policy import (
    MAX_INTELLIGENCE_FILES,
    MAX_INTELLIGENCE_BYTES,
    MAX_INTELLIGENCE_WARNINGS,
    INTELLIGENCE_CONTENT_EXTENSIONS,
    INTELLIGENCE_CONFIG_FILES
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisWarning
)

from app.schemas.intelligence_report import (
    ContentRetrievalStatistics
)


@dataclass
class ContextBuildResult:

    context: RepositoryContext

    statistics: ContentRetrievalStatistics

    warnings: list[AnalysisWarning]


class RepositoryContextService:

    def __init__(
        self,
        github_client: GitHubClient
    ):

        self.repository_service = (
            RepositoryService(github_client)
        )

        self.tree_service = (
            RepositoryTreeService(github_client)
        )

        self.filter_service = FileFilterService()

        self.content_service = (
            FileContentService(github_client)
        )

    def _is_content_candidate(
        self,
        entry
    ) -> bool:

        path = PurePosixPath(entry.path)

        filename = path.name.lower()

        if detect_manifest_type(filename):

            return True

        if filename in INTELLIGENCE_CONFIG_FILES:

            return True

        if filename.startswith("dockerfile."):

            return True

        if (
            path.suffix.lower()
            in INTELLIGENCE_CONTENT_EXTENSIONS
        ):

            return True

        return False

    def _get_priority(
        self,
        entry
    ) -> tuple:

        path = PurePosixPath(entry.path)

        filename = path.name.lower()

        if detect_manifest_type(filename):

            priority = 0

        elif filename in {
            "main.py",
            "app.py",
            "manage.py",
            "__main__.py",
            "server.py",
            "index.js",
            "index.ts",
            "main.jsx",
            "main.tsx"
        }:

            priority = 1

        elif self.filter_service.get_file_priority(
            entry
        ) == 4:

            priority = 5

        elif path.suffix.lower() in {
            ".py",
            ".pyi"
        }:

            priority = 2

        elif (
            filename in INTELLIGENCE_CONFIG_FILES
            or filename.startswith("dockerfile.")
        ):

            priority = 3

        else:

            priority = 4

        return (
            priority,
            len(path.parts),
            entry.path
        )

    def build_context(
        self,
        repository_url: str,
        branch: str | None = None,
        *,
        max_files: int | None = None,
        max_bytes: int | None = None,
    ) -> ContextBuildResult:

        snapshot = (
            self.repository_service
            .get_repository_snapshot(
                repository_url,
                branch
            )
        )

        tree = self.tree_service.get_repository_tree(
            snapshot
        )

        filtered = (
            self.filter_service
            .filter_repository_files(tree)
        )

        warnings = []

        languages = None

        try:

            languages = (
                self.repository_service
                .get_repository_languages(
                    snapshot.repository
                )
            )

        except GitHubAuthenticationError:

            raise

        except GitHubAPIError:

            warnings.append(
                AnalysisWarning(
                    code="LANGUAGE_RETRIEVAL_FAILED",
                    message=(
                        "Unable to retrieve GitHub "
                        "language statistics"
                    )
                )
            )

        except GitHubRateLimitError:

            raise

        candidates = sorted(
            (
                entry
                for entry in filtered.selected_files
                if self._is_content_candidate(entry)
            ),
            key=self._get_priority
        )

        file_contents = {}

        attempted_files = 0

        failed_files = 0

        attempted_bytes = 0

        downloaded_bytes = 0

        limit_reached = False

        for entry in candidates:

            if attempted_files >= min(MAX_INTELLIGENCE_FILES, max_files or MAX_INTELLIGENCE_FILES):

                limit_reached = True

                break

            if (
                attempted_bytes + entry.size
                > min(MAX_INTELLIGENCE_BYTES, max_bytes or MAX_INTELLIGENCE_BYTES)
            ):

                limit_reached = True

                continue

            attempted_files += 1

            attempted_bytes += entry.size

            try:

                content = (
                    self.content_service
                    .get_file_content(
                        snapshot,
                        entry
                    )
                )

                file_contents[entry.path] = content

                downloaded_bytes += content.size

            except GitHubAuthenticationError:

                raise

            except GitHubRateLimitError:

                failed_files += 1

                warnings.append(
                    AnalysisWarning(
                        code="GITHUB_RATE_LIMIT_REACHED",
                        message=(
                            "File retrieval stopped "
                            "because of GitHub rate limits"
                        ),
                        file_path=entry.path
                    )
                )

                break

            except (
                GitHubAPIError,
                FileContentError
            ):

                failed_files += 1

                if len(warnings) < MAX_INTELLIGENCE_WARNINGS:

                    warnings.append(
                        AnalysisWarning(
                            code="FILE_RETRIEVAL_FAILED",
                            message=(
                                "Unable to retrieve "
                                "verified file content"
                            ),
                            file_path=entry.path
                        )
                    )

        if limit_reached:

            warnings.append(
                AnalysisWarning(
                    code="CONTENT_RETRIEVAL_LIMIT_REACHED",
                    message=(
                        "Repository content retrieval "
                        "limit reached"
                    )
                )
            )

        statistics = ContentRetrievalStatistics(
            eligible_files=len(candidates),

            attempted_files=attempted_files,

            downloaded_files=len(file_contents),

            failed_files=failed_files,

            skipped_files=(
                len(candidates) - attempted_files
            ),

            downloaded_bytes=downloaded_bytes,

            limit_reached=limit_reached
        )

        context = RepositoryContext(
            snapshot=snapshot,

            tree=tree,

            filtered_files=filtered,

            languages=languages,

            file_contents=file_contents
        )

        return ContextBuildResult(
            context=context,

            statistics=statistics,

            warnings=warnings
        )

