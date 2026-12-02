import ast

from collections import defaultdict
from dataclasses import dataclass

from app.metrics.code_normalizer import (
    CodeNormalizer,
    NormalizationLimitError
)

from app.parsers.python_parser import (
    ParsedPythonFile
)

from app.core.quality_policy import (
    MIN_DUPLICATE_STATEMENTS,
    MIN_DUPLICATE_BLOCK_LINES,
    MAX_DUPLICATION_WINDOWS,
    MAX_DUPLICATE_OCCURRENCES_PER_GROUP,
    MAX_DUPLICATE_GROUPS
)


@dataclass(frozen=True, slots=True)
class DuplicateOccurrence:

    file_path: str

    start_line: int

    end_line: int

    start_column: int

    end_column: int


@dataclass(frozen=True, slots=True)
class DuplicateGroup:

    fingerprint: str

    statement_count: int

    occurrences: tuple[DuplicateOccurrence, ...]


@dataclass(frozen=True, slots=True)
class DuplicationMetrics:

    total_groups: int

    total_occurrences: int

    affected_files: int

    duplicated_lines: int

    total_analyzed_lines: int

    duplication_percentage: float

    analyzed_windows: int

    truncated: bool


@dataclass(frozen=True, slots=True)
class DuplicationResult:

    groups: tuple[DuplicateGroup, ...]

    metrics: DuplicationMetrics

class StatementSequenceDiscovery:

    def discover(
        self,
        tree: ast.Module
    ):

        for node in ast.walk(tree):

            for _, value in ast.iter_fields(node):

                if (
                    isinstance(value, list)
                    and value
                    and all(
                        isinstance(item, ast.stmt)
                        for item in value
                    )
                ):

                    yield value

class DuplicationDetector:

    def __init__(
        self,
        minimum_statements=MIN_DUPLICATE_STATEMENTS,
        minimum_lines=MIN_DUPLICATE_BLOCK_LINES
    ):

        if minimum_statements < 2:

            raise ValueError(
                "At least two statements are required"
            )

        if minimum_lines < 1:

            raise ValueError(
                "Minimum lines must be positive"
            )

        self.minimum_statements = (
            minimum_statements
        )

        self.minimum_lines = minimum_lines

        self.normalizer = CodeNormalizer()

        self.discovery = (
            StatementSequenceDiscovery()
        )

    @staticmethod
    def _overlaps(first, second):

        return (
            first.file_path == second.file_path
            and first.start_line <= second.end_line
            and second.start_line <= first.end_line
        )

    def _collect_candidates(
        self,
        parsed_files
    ):

        candidates = defaultdict(list)

        analyzed_windows = 0

        truncated = False

        for path, parsed in sorted(
            parsed_files.items()
        ):

            for statements in self.discovery.discover(
                parsed.tree
            ):

                if (
                    len(statements)
                    < self.minimum_statements
                ):

                    continue

                fingerprints = []

                for statement in statements:

                    try:

                        fingerprints.append(
                            self.normalizer.fingerprint(
                                statement
                            )
                        )

                    except NormalizationLimitError:

                        fingerprints.append(None)

                        truncated = True

                window_count = (
                    len(statements)
                    - self.minimum_statements
                    + 1
                )

                for index in range(window_count):

                    if (
                        analyzed_windows
                        >= MAX_DUPLICATION_WINDOWS
                    ):

                        return (
                            candidates,
                            analyzed_windows,
                            True
                        )

                    analyzed_windows += 1

                    end_index = (
                        index
                        + self.minimum_statements
                    )

                    window = fingerprints[
                        index:end_index
                    ]

                    if None in window:

                        continue

                    first = statements[index]

                    last = statements[end_index - 1]

                    start_line = first.lineno

                    end_line = (
                        last.end_lineno
                        or last.lineno
                    )

                    if (
                        end_line - start_line + 1
                        < self.minimum_lines
                    ):

                        continue

                    fingerprint = (
                        self.normalizer.fingerprint_block(
                            window
                        )
                    )

                    occurrence = DuplicateOccurrence(
                        file_path=path,

                        start_line=start_line,

                        end_line=end_line,

                        start_column=first.col_offset,

                        end_column=(
                            last.end_col_offset
                            or 0
                        )
                    )

                    occurrences = candidates[
                        fingerprint
                    ]

                    if occurrence in occurrences:

                        continue

                    if (
                        len(occurrences)
                        >= MAX_DUPLICATE_OCCURRENCES_PER_GROUP
                    ):

                        truncated = True

                        continue

                    occurrences.append(occurrence)

        return (
            candidates,
            analyzed_windows,
            truncated
        )

    def _build_groups(
        self,
        candidates
    ):

        groups = []

        truncated = False

        for fingerprint, occurrences in sorted(
            candidates.items()
        ):

            if len(occurrences) < 2:

                continue

            ordered = sorted(
                occurrences,
                key=lambda occurrence: (
                    occurrence.file_path,
                    occurrence.start_line,
                    occurrence.start_column,
                    occurrence.end_line
                )
            )

            non_overlapping = []

            for occurrence in ordered:

                if any(
                    self._overlaps(
                        occurrence,
                        existing
                    )
                    for existing in non_overlapping
                ):

                    continue

                non_overlapping.append(
                    occurrence
                )

            if len(non_overlapping) < 2:

                continue

            if len(groups) >= MAX_DUPLICATE_GROUPS:

                truncated = True

                break

            groups.append(
                DuplicateGroup(
                    fingerprint=fingerprint,

                    statement_count=(
                        self.minimum_statements
                    ),

                    occurrences=tuple(
                        non_overlapping
                    )
                )
            )

        return groups, truncated

    def _calculate_metrics(
        self,
        groups,
        parsed_files,
        analyzed_windows,
        truncated
    ):

        intervals = defaultdict(list)

        total_occurrences = 0

        for group in groups:

            total_occurrences += len(
                group.occurrences
            )

            for occurrence in group.occurrences:

                intervals[
                    occurrence.file_path
                ].append((
                    occurrence.start_line,
                    occurrence.end_line
                ))

        duplicated_lines = 0

        for ranges in intervals.values():

            merged = []

            for start, end in sorted(ranges):

                if (
                    merged
                    and start <= merged[-1][1] + 1
                ):

                    previous_start, previous_end = (
                        merged[-1]
                    )

                    merged[-1] = (
                        previous_start,
                        max(previous_end, end)
                    )

                else:

                    merged.append((start, end))

            duplicated_lines += sum(
                end - start + 1
                for start, end in merged
            )

        total_analyzed_lines = sum(
            parsed.metrics.total_lines
            for parsed in parsed_files.values()
        )

        percentage = (
            duplicated_lines
            / total_analyzed_lines
            * 100
            if total_analyzed_lines
            else 0.0
        )

        return DuplicationMetrics(
            total_groups=len(groups),

            total_occurrences=total_occurrences,

            affected_files=len(intervals),

            duplicated_lines=duplicated_lines,

            total_analyzed_lines=(
                total_analyzed_lines
            ),

            duplication_percentage=round(
                percentage,
                2
            ),

            analyzed_windows=analyzed_windows,

            truncated=truncated
        )

    def detect(
        self,
        parsed_files: dict[str, ParsedPythonFile]
    ) -> DuplicationResult:

        for path, parsed in parsed_files.items():

            if path != parsed.path:

                raise ValueError(
                    "Parsed file path mismatch"
                )

        (
            candidates,
            analyzed_windows,
            candidate_truncated
        ) = self._collect_candidates(
            parsed_files
        )

        groups, group_truncated = (
            self._build_groups(candidates)
        )

        truncated = (
            candidate_truncated
            or group_truncated
        )

        metrics = self._calculate_metrics(
            groups,
            parsed_files,
            analyzed_windows,
            truncated
        )

        return DuplicationResult(
            groups=tuple(groups),

            metrics=metrics
        )