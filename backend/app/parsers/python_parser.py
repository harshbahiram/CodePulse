import ast
import textwrap

from collections import Counter
from dataclasses import dataclass

from app.core.ast_policy import (
    MAX_SOURCE_BYTES,
    MAX_AST_NODES,
    MAX_AST_DEPTH
)

from app.parsers.exceptions import (
    PythonSyntaxError,
    PythonSourceLimitError,
    PythonASTLimitError,
    InvalidPythonSourceError
)

from app.schemas.python_ast import (
    PythonASTMetrics
)


@dataclass(frozen=True, slots=True)
class ParsedPythonFile:

    path: str

    tree: ast.Module

    metrics: PythonASTMetrics


class PythonASTParser:

    def _validate_source(
        self,
        source: str
    ) -> int:

        if not isinstance(source, str):

            raise InvalidPythonSourceError(
                "Python source must be a string"
            )

        if len(source) > MAX_SOURCE_BYTES:

            raise PythonSourceLimitError(
                "Python source exceeds size limit"
            )

        if "\x00" in source:

            raise InvalidPythonSourceError(
                "Python source contains null bytes"
            )

        try:

            source_bytes = len(
                source.encode("utf-8")
            )

        except UnicodeEncodeError:

            raise InvalidPythonSourceError(
                "Python source contains invalid Unicode"
            ) from None

        if source_bytes > MAX_SOURCE_BYTES:

            raise PythonSourceLimitError(
                "Python source exceeds size limit"
            )

        return source_bytes

    def _create_ast(
        self,
        source: str
    ) -> ast.Module:

        try:

            return ast.parse(
                textwrap.dedent(source),
                filename="<repository-source>",
                mode="exec"
            )

        except SyntaxError as exc:

            raise PythonSyntaxError(
                "Invalid Python syntax",
                line_number=(
                    exc.lineno
                    if exc.lineno and exc.lineno > 0
                    else None
                ),
                column=(
                    exc.offset
                    if exc.offset and exc.offset > 0
                    else None
                )
            ) from None

        except RecursionError:

            raise PythonASTLimitError(
                "Python parser recursion limit exceeded"
            ) from None

        except (ValueError, UnicodeError):

            raise InvalidPythonSourceError(
                "Unable to parse Python source"
            ) from None

    def _inspect_tree(
        self,
        tree: ast.Module
    ) -> tuple[int, int, dict[str, int]]:

        stack = [(tree, 1)]

        node_counts = Counter()

        total_nodes = 0

        max_depth = 0

        while stack:

            node, depth = stack.pop()

            total_nodes += 1

            if total_nodes > MAX_AST_NODES:

                raise PythonASTLimitError(
                    "Python AST node limit exceeded"
                )

            if depth > MAX_AST_DEPTH:

                raise PythonASTLimitError(
                    "Python AST depth limit exceeded"
                )

            max_depth = max(
                max_depth,
                depth
            )

            node_counts[
                type(node).__name__
            ] += 1

            for child in ast.iter_child_nodes(node):

                stack.append(
                    (child, depth + 1)
                )

        return (
            total_nodes,
            max_depth,
            dict(sorted(node_counts.items()))
        )

    def _calculate_line_metrics(
        self,
        source: str
    ) -> tuple[int, int, int]:

        lines = source.splitlines()

        total_lines = len(lines)

        blank_lines = sum(
            not line.strip()
            for line in lines
        )

        non_empty_lines = (
            total_lines - blank_lines
        )

        return (
            total_lines,
            non_empty_lines,
            blank_lines
        )

    def parse(
        self,
        path: str,
        source: str
    ) -> ParsedPythonFile:

        source_bytes = self._validate_source(
            source
        )

        tree = self._create_ast(
            source
        )

        (
            total_nodes,
            max_depth,
            node_counts
        ) = self._inspect_tree(tree)

        (
            total_lines,
            non_empty_lines,
            blank_lines
        ) = self._calculate_line_metrics(
            source
        )

        metrics = PythonASTMetrics(
            total_lines=total_lines,
            non_empty_lines=non_empty_lines,
            blank_lines=blank_lines,
            source_bytes=source_bytes,
            total_nodes=total_nodes,
            max_depth=max_depth,
            node_counts=node_counts
        )

        return ParsedPythonFile(
            path=path,
            tree=tree,
            metrics=metrics
        )

