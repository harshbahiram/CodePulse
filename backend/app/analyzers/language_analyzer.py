from collections import defaultdict
from pathlib import PurePosixPath

from app.analyzers.base import BaseAnalyzer

from app.core.file_policy import IGNORED_DIRECTORIES

from app.core.language_policy import (
    LANGUAGE_EXTENSIONS,
    TECHNOLOGY_FILES,
    TECHNOLOGY_EXTENSIONS
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus,
    AnalysisWarning
)

from app.schemas.language import (
    LanguageStatistics,
    TechnologyDetection,
    LanguageAnalysisResult
)


class LanguageAnalyzer(
    BaseAnalyzer[LanguageAnalysisResult]
):

    @property
    def name(self) -> str:

        return "language_analyzer"

    def _is_ignored(
        self,
        path: PurePosixPath
    ) -> bool:

        return any(
            part.lower() in IGNORED_DIRECTORIES
            for part in path.parts[:-1]
        )

    def _detect_language(
        self,
        path: PurePosixPath
    ) -> str | None:

        return LANGUAGE_EXTENSIONS.get(
            path.suffix.lower()
        )

    def _detect_technologies(
        self,
        path: PurePosixPath
    ) -> set[tuple[str, str]]:

        detected = set()

        filename = path.name.lower()

        extension = path.suffix.lower()

        normalized_path = path.as_posix().lower()

        if filename in TECHNOLOGY_FILES:

            detected.add(
                TECHNOLOGY_FILES[filename]
            )

        if extension in TECHNOLOGY_EXTENSIONS:

            detected.add(
                TECHNOLOGY_EXTENSIONS[extension]
            )

        if filename.startswith("dockerfile."):

            detected.add(
                ("Docker", "containerization")
            )

        if (
            normalized_path.startswith(
                ".github/workflows/"
            )
            and extension in {".yml", ".yaml"}
        ):

            detected.add(
                ("GitHub Actions", "ci_cd")
            )

        if (
            normalized_path == ".circleci/config.yml"
            or normalized_path == ".circleci/config.yaml"
        ):

            detected.add(
                ("CircleCI", "ci_cd")
            )

        return detected

    def analyze(
        self,
        context: RepositoryContext
    ) -> LanguageAnalysisResult:

        language_counts = defaultdict(int)

        language_bytes = defaultdict(int)

        technology_evidence = defaultdict(set)

        warnings = []

        total_analyzed_files = 0

        total_language_files = 0

        unclassified_files = 0

        ignored_files = 0

        for entry in context.tree.entries:

            if not entry.is_file:
                continue

            path = PurePosixPath(entry.path)

            if self._is_ignored(path):

                ignored_files += 1

                continue

            total_analyzed_files += 1

            language = self._detect_language(path)

            if language is not None:

                language_counts[language] += 1

                language_bytes[language] += (
                    entry.size or 0
                )

                total_language_files += 1

            else:

                unclassified_files += 1

            technologies = self._detect_technologies(
                path
            )

            for technology in technologies:

                technology_evidence[technology].add(
                    entry.path
                )

        total_language_bytes = sum(
            language_bytes.values()
        )

        language_statistics = []

        for language in language_counts:

            size = language_bytes[language]

            percentage = (
                size / total_language_bytes * 100
                if total_language_bytes > 0
                else 0.0
            )

            language_statistics.append(
                LanguageStatistics(
                    language=language,
                    file_count=language_counts[language],
                    total_bytes=size,
                    percentage=round(percentage, 2)
                )
            )

        language_statistics.sort(
            key=lambda item: (
                -item.total_bytes,
                -item.file_count,
                item.language
            )
        )

        detected_technologies = []

        for (
            technology,
            category
        ), evidence in sorted(
            technology_evidence.items()
        ):

            detected_technologies.append(
                TechnologyDetection(
                    name=technology,
                    category=category,
                    evidence=sorted(evidence)
                )
            )

        primary_language = (
            language_statistics[0].language
            if language_statistics
            else None
        )

        status = AnalysisStatus.SUCCESS

        if context.tree.truncated:

            status = AnalysisStatus.PARTIAL

            warnings.append(
                AnalysisWarning(
                    code="TREE_TRUNCATED",
                    message=(
                        "Language statistics are based "
                        "on an incomplete repository tree"
                    )
                )
            )

        if not language_statistics:

            warnings.append(
                AnalysisWarning(
                    code="NO_LANGUAGES_DETECTED",
                    message=(
                        "No supported programming "
                        "languages were detected"
                    )
                )
            )

        github_languages = (
            context.languages.languages
            if context.languages is not None
            else {}
        )

        return LanguageAnalysisResult(
            analyzer_name=self.name,
            status=status,
            warnings=warnings,
            primary_language=primary_language,
            languages=language_statistics,
            technologies=detected_technologies,
            github_languages=github_languages,
            total_analyzed_files=total_analyzed_files,
            total_language_files=total_language_files,
            total_language_bytes=total_language_bytes,
            unclassified_files=unclassified_files,
            ignored_files=ignored_files,
            tree_truncated=context.tree.truncated
        )