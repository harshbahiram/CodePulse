import ast

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class UnreachableBlock:

    start_line: int

    end_line: int

    start_column: int

    end_column: int

    statement_count: int

    termination_line: int

    termination_type: str


@dataclass(frozen=True, slots=True)
class ReachabilityResult:

    unreachable_blocks: tuple[
        UnreachableBlock, ...
    ]

    total_unreachable_statements: int

class ReachabilityAnalyzer:

    TERMINATORS = (
        ast.Return,
        ast.Raise,
        ast.Break,
        ast.Continue
    )

    def _statement_terminates(
        self,
        statement
    ):

        if isinstance(
            statement,
            self.TERMINATORS
        ):

            return True

        if isinstance(statement, ast.If):

            return (
                bool(statement.orelse)

                and self._block_terminates(
                    statement.body
                )

                and self._block_terminates(
                    statement.orelse
                )
            )

        return False

    def _block_terminates(
        self,
        statements
    ):

        return any(
            self._statement_terminates(
                statement
            )
            for statement in statements
        )

    def _inspect_block(
        self,
        statements,
        results
    ):

        terminator = None

        for index, statement in enumerate(
            statements
        ):

            if terminator is not None:

                remaining = statements[index:]

                first = remaining[0]

                last = remaining[-1]

                results.append(
                    UnreachableBlock(
                        start_line=first.lineno,

                        end_line=(
                            last.end_lineno
                            or last.lineno
                        ),

                        start_column=(
                            first.col_offset
                        ),

                        end_column=(
                            last.end_col_offset
                            or 0
                        ),

                        statement_count=len(
                            remaining
                        ),

                        termination_line=(
                            terminator.lineno
                        ),

                        termination_type=(
                            type(terminator).__name__
                            .lower()
                        )
                    )
                )

                break

            self._inspect_children(
                statement,
                results
            )

            if self._statement_terminates(
                statement
            ):

                terminator = statement

    def _inspect_children(
        self,
        node,
        results
    ):

        for _, value in ast.iter_fields(node):

            if isinstance(value, list):

                if (
                    value
                    and all(
                        isinstance(item, ast.stmt)
                        for item in value
                    )
                ):

                    self._inspect_block(
                        value,
                        results
                    )

                else:

                    for item in value:

                        if isinstance(
                            item,
                            ast.AST
                        ):

                            self._inspect_children(
                                item,
                                results
                            )

            elif isinstance(value, ast.AST):

                self._inspect_children(
                    value,
                    results
                )

    def analyze(
        self,
        tree: ast.Module
    ) -> ReachabilityResult:

        if not isinstance(tree, ast.Module):

            raise TypeError(
                "Expected a Python module AST"
            )

        results = []

        self._inspect_block(
            tree.body,
            results
        )

        ordered = tuple(
            sorted(
                results,
                key=lambda block: (
                    block.start_line,
                    block.start_column
                )
            )
        )

        return ReachabilityResult(
            unreachable_blocks=ordered,

            total_unreachable_statements=sum(
                block.statement_count
                for block in ordered
            )
        )