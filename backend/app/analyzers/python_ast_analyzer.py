from collections import Counter
from pathlib import PurePosixPath

from app.analyzers.base import BaseAnalyzer

from app.core.ast_policy import (
    PYTHON_EXTENSIONS,
    MAX_PARSED_FILES
)

from app.core.file_policy import (
    IGNORED_DIRECTORIES
)

from app.parsers.python_parser import (
    PythonASTParser,
    ParsedPythonFile
)

from app.parsers.exceptions import (
    PythonParserError
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus,
    AnalysisWarning
)

from app.schemas.python_ast import (
    PythonParseStatus,
    PythonParseErrorInfo,
    PythonFileParseResult,
    PythonASTStatistics,
    PythonASTAnalysisResult
)


class PythonASTAnalyzer(
    BaseAnalyzer[PythonASTAnalysisResult]
):

    def __init__(self):

        self.parser = PythonASTParser()

    @property
    def name(self) -> str:

        return "python_ast_analyzer"

    def _is_python_file(
        self,
        path: str
    ) -> bool:

        file_path = PurePosixPath(path)

        if any(
            part.lower() in IGNORED_DIRECTORIES
            for part in file_path.parts[:-1]
        ):

            return False

        return (
            file_path.suffix.lower()
            in PYTHON_EXTENSIONS
        )

    def _calculate_statistics(
        self,
        results: list[PythonFileParseResult]
    ) -> PythonASTStatistics:

        parsed = [
            result
            for result in results
            if result.status == PythonParseStatus.PARSED
        ]

        metrics = [
            result.metrics
            for result in parsed
            if result.metrics is not None
        ]

        node_counts = Counter()

        for item in metrics:

            node_counts.update(
                item.node_counts
            )

        return PythonASTStatistics(
            total_python_files=len(results),

            parsed_files=len(parsed),

            failed_files=sum(
                result.status == PythonParseStatus.FAILED
                for result in results
            ),

            skipped_files=sum(
                result.status == PythonParseStatus.SKIPPED
                for result in results
            ),

            total_lines=sum(
                item.total_lines
                for item in metrics
            ),

            total_non_empty_lines=sum(
                item.non_empty_lines
                for item in metrics
            ),

            total_blank_lines=sum(
                item.blank_lines
                for item in metrics
            ),

            total_source_bytes=sum(
                item.source_bytes
                for item in metrics
            ),

            total_ast_nodes=sum(
                item.total_nodes
                for item in metrics
            ),

            max_ast_depth=max(
                (
                    item.max_depth
                    for item in metrics
                ),
                default=0
            ),

            node_counts=dict(
                sorted(node_counts.items())
            )
        )

    def analyze_with_trees(
        self,
        context: RepositoryContext
    ) -> tuple[
        PythonASTAnalysisResult,
        dict[str, ParsedPythonFile]
    ]:

        results = []

        warnings = []

        parsed_files = {}

        parsing_attempts = 0

        missing_files = 0

        parsing_limit_reached = False

        for entry in sorted(
            context.tree.entries,
            key=lambda item: item.path
        ):

            if not entry.is_file:

                continue

            if not self._is_python_file(
                entry.path
            ):

                continue

            file_content = context.file_contents.get(
                entry.path
            )

            if file_content is None:

                missing_files += 1

                results.append(
                    PythonFileParseResult(
                        path=entry.path,
                        status=PythonParseStatus.SKIPPED,
                        skip_reason="content_unavailable"
                    )
                )

                continue

            if parsing_attempts >= MAX_PARSED_FILES:

                parsing_limit_reached = True

                results.append(
                    PythonFileParseResult(
                        path=entry.path,
                        status=PythonParseStatus.SKIPPED,
                        skip_reason="parsing_limit_reached"
                    )
                )

                continue

            parsing_attempts += 1

            try:

                parsed = self.parser.parse(
                    path=entry.path,
                    source=file_content.content
                )

                parsed_files[entry.path] = parsed

                results.append(
                    PythonFileParseResult(
                        path=entry.path,
                        status=PythonParseStatus.PARSED,
                        metrics=parsed.metrics
                    )
                )

            except PythonParserError as exc:

                results.append(
                    PythonFileParseResult(
                        path=entry.path,
                        status=PythonParseStatus.FAILED,
                        error=PythonParseErrorInfo(
                            code=exc.code,
                            message=str(exc),
                            line_number=exc.line_number,
                            column=exc.column
                        )
                    )
                )

                warnings.append(
                    AnalysisWarning(
                        code=exc.code,
                        message=str(exc),
                        file_path=entry.path
                    )
                )

        if missing_files:

            warnings.append(
                AnalysisWarning(
                    code="MISSING_PYTHON_CONTENT",
                    message=(
                        f"Source content unavailable for "
                        f"{missing_files} Python files"
                    )
                )
            )

        if parsing_limit_reached:

            warnings.append(
                AnalysisWarning(
                    code="PYTHON_PARSING_LIMIT_REACHED",
                    message=(
                        "Repository Python parsing limit reached"
                    )
                )
            )

        if context.tree.truncated:

            warnings.append(
                AnalysisWarning(
                    code="TREE_TRUNCATED",
                    message=(
                        "Python analysis is based on "
                        "an incomplete repository tree"
                    )
                )
            )

        statistics = self._calculate_statistics(
            results
        )

        report = PythonASTAnalysisResult(
            analyzer_name=self.name,

            status=(
                AnalysisStatus.PARTIAL
                if warnings
                else AnalysisStatus.SUCCESS
            ),

            warnings=warnings,

            files=results,

            statistics=statistics,

            tree_truncated=context.tree.truncated,

            parsing_limit_reached=parsing_limit_reached
        )

        return report, parsed_files

    def analyze(
        self,
        context: RepositoryContext
    ) -> PythonASTAnalysisResult:

        report, _ = self.analyze_with_trees(
            context
        )

        return report