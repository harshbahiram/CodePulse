import ast

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ExceptionHandlerInfo:

    start_line: int
    end_line: int

    start_column: int
    end_column: int

    is_bare: bool

    broad_exception_types: tuple[str, ...]

    is_silent: bool

    is_exception_group: bool

    directly_reraises: bool


@dataclass(frozen=True, slots=True)
class ExceptionHandlingMetrics:

    total_handlers: int

    bare_handlers: int

    broad_handlers: int

    silent_handlers: int

    exception_group_handlers: int

    directly_reraising_handlers: int


@dataclass(frozen=True, slots=True)
class ExceptionHandlingResult:

    handlers: tuple[ExceptionHandlerInfo, ...]

    metrics: ExceptionHandlingMetrics

class ExceptionHandlingAnalyzer:

    BROAD_EXCEPTION_TYPES = frozenset({
        "Exception",
        "BaseException",
        "ExceptionGroup",
        "BaseExceptionGroup"
    })

    def _get_broad_types(
        self,
        expression: ast.AST | None
    ) -> set[str]:

        if expression is None:
            return set()

        if isinstance(expression, ast.Name):

            if expression.id in self.BROAD_EXCEPTION_TYPES:

                return {expression.id}

        if isinstance(expression, ast.Attribute):

            if (
                isinstance(expression.value, ast.Name)

                and expression.value.id == "builtins"

                and expression.attr
                in self.BROAD_EXCEPTION_TYPES
            ):

                return {expression.attr}

        if isinstance(expression, ast.Tuple):

            results = set()

            for item in expression.elts:

                results.update(
                    self._get_broad_types(item)
                )

            return results

        return set()

    @staticmethod
    def _is_silent_statement(
        statement: ast.stmt
    ) -> bool:

        if isinstance(statement, ast.Pass):

            return True

        if isinstance(statement, ast.Expr):

            if isinstance(
                statement.value,
                ast.Constant
            ):

                return True

        return False

    def _is_silent_handler(
        self,
        handler: ast.ExceptHandler
    ) -> bool:

        return (
            bool(handler.body)

            and all(
                self._is_silent_statement(statement)
                for statement in handler.body
            )
        )

    @staticmethod
    def _directly_reraises(
        handler: ast.ExceptHandler
    ) -> bool:

        return (
            len(handler.body) == 1

            and isinstance(
                handler.body[0],
                ast.Raise
            )

            and handler.body[0].exc is None
        )

    def _analyze_handler(
        self,
        handler: ast.ExceptHandler,
        *,
        is_exception_group: bool
    ) -> ExceptionHandlerInfo:

        broad_types = self._get_broad_types(
            handler.type
        )

        return ExceptionHandlerInfo(
            start_line=handler.lineno,

            end_line=(
                handler.end_lineno
                or handler.lineno
            ),

            start_column=handler.col_offset,

            end_column=(
                handler.end_col_offset
                or handler.col_offset
            ),

            is_bare=handler.type is None,

            broad_exception_types=tuple(
                sorted(broad_types)
            ),

            is_silent=self._is_silent_handler(
                handler
            ),

            is_exception_group=is_exception_group,

            directly_reraises=(
                self._directly_reraises(handler)
            )
        )

    def analyze(
        self,
        tree: ast.Module
    ) -> ExceptionHandlingResult:

        if not isinstance(tree, ast.Module):

            raise TypeError(
                "Expected a Python module AST"
            )

        handlers = []

        for node in ast.walk(tree):

            if not isinstance(
                node,
                (ast.Try, ast.TryStar)
            ):

                continue

            is_exception_group = isinstance(
                node,
                ast.TryStar
            )

            for handler in node.handlers:

                handlers.append(
                    self._analyze_handler(
                        handler,

                        is_exception_group=(
                            is_exception_group
                        )
                    )
                )

        ordered = tuple(
            sorted(
                handlers,

                key=lambda handler: (
                    handler.start_line,
                    handler.start_column
                )
            )
        )

        metrics = ExceptionHandlingMetrics(
            total_handlers=len(ordered),

            bare_handlers=sum(
                handler.is_bare
                for handler in ordered
            ),

            broad_handlers=sum(
                bool(handler.broad_exception_types)
                for handler in ordered
            ),

            silent_handlers=sum(
                handler.is_silent
                for handler in ordered
            ),

            exception_group_handlers=sum(
                handler.is_exception_group
                for handler in ordered
            ),

            directly_reraising_handlers=sum(
                handler.directly_reraises
                for handler in ordered
            )
        )

        return ExceptionHandlingResult(
            handlers=ordered,
            metrics=metrics
        )

