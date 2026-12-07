import ast
import re

from dataclasses import dataclass
from enum import Enum

from app.core.performance_policy import (
    DATABASE_RECEIVER_HINTS,
    DATABASE_IMPORT_HINTS,
    DATABASE_READ_METHODS,
    DATABASE_WRITE_METHODS,
    DATABASE_INSERT_METHODS,
    DATABASE_BULK_METHODS,
    DATABASE_BOUNDING_METHODS,
    DATABASE_SQL_READ_KEYWORDS,
    DATABASE_SQL_WRITE_KEYWORDS,
    MAX_DATABASE_PATTERNS_PER_FILE,
)


class DatabasePatternType(str, Enum):
    N_PLUS_ONE = "n_plus_one"

    WRITE_IN_LOOP = "write_in_loop"

    REPEATED_COMMIT = "repeated_commit"

    UNBOUNDED_RETRIEVAL = "unbounded_retrieval"

    INDIVIDUAL_INSERT = "individual_insert"


@dataclass(frozen=True, slots=True)
class DatabasePattern:
    pattern_type: DatabasePatternType

    line_number: int

    column: int

    end_line: int

    loop_depth: int

    operation: str

    receiver: str | None = None


class DatabasePerformanceVisitor(ast.NodeVisitor):

    def __init__(self):
        self.patterns: list[DatabasePattern] = []

        self.loop_depth = 0

        self.database_imports: set[str] = set()

        self.truncated = False

    @staticmethod
    def discover_database_imports(tree):
        imports = set()

        for node in ast.walk(tree):

            if isinstance(node, ast.Import):
                names = [
                    alias.name
                    for alias in node.names
                ]

            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]

            else:
                continue

            for name in names:
                for hint in DATABASE_IMPORT_HINTS:
                    if (
                        name == hint
                        or name.startswith(hint + ".")
                    ):
                        imports.add(name)

        return imports

    @staticmethod
    def expression_parts(node):
        if isinstance(node, ast.Name):
            return [node.id]

        if isinstance(node, ast.Attribute):
            return (
                DatabasePerformanceVisitor
                .expression_parts(node.value)
                + [node.attr]
            )

        if isinstance(node, ast.Call):
            return (
                DatabasePerformanceVisitor
                .expression_parts(node.func)
            )

        if isinstance(node, ast.Subscript):
            return (
                DatabasePerformanceVisitor
                .expression_parts(node.value)
            )

        return []

    def is_database_receiver(self, node):
        parts = self.expression_parts(node)

        normalized = {
            part.lower()
            for part in parts
        }

        if normalized & DATABASE_RECEIVER_HINTS:
            return True

        if self.database_imports:
            if normalized & {
                "query",
                "queryset",
                "cursor",
                "session",
            }:
                return True

        return False

    def has_result_bound(self, node):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute):
                method = node.func.attr

                if method in DATABASE_BOUNDING_METHODS:
                    return True

                return self.has_result_bound(
                    node.func.value
                )

        if isinstance(node, ast.Attribute):
            return self.has_result_bound(node.value)

        if isinstance(node, ast.Subscript):
            if isinstance(node.slice, ast.Slice):
                return node.slice.upper is not None

            return self.has_result_bound(node.value)

        return False

    @staticmethod
    def sql_keyword(node):
        if not isinstance(node, ast.Constant):
            return None

        if not isinstance(node.value, str):
            return None

        match = re.match(
            r"^\s*([A-Za-z]+)",
            node.value,
        )

        if not match:
            return None

        return match.group(1).upper()

    def emit(
        self,
        pattern_type,
        node,
        operation,
        receiver=None,
    ):
        if (
            len(self.patterns)
            >= MAX_DATABASE_PATTERNS_PER_FILE
        ):
            self.truncated = True
            return

        self.patterns.append(
            DatabasePattern(
                pattern_type=pattern_type,
                line_number=getattr(
                    node, "lineno", 1
                ),
                column=getattr(
                    node, "col_offset", 0
                ),
                end_line=(
                    getattr(node, "end_lineno", None)
                    or getattr(node, "lineno", 1)
                ),
                loop_depth=self.loop_depth,
                operation=operation,
                receiver=receiver,
            )
        )

    def analyze_execute(
        self,
        node,
        receiver,
    ):
        if self.loop_depth == 0:
            return

        if not node.args:
            return

        keyword = self.sql_keyword(node.args[0])

        if keyword in DATABASE_SQL_READ_KEYWORDS:
            self.emit(
                DatabasePatternType.N_PLUS_ONE,
                node,
                "execute SELECT",
                receiver,
            )

        elif keyword in DATABASE_SQL_WRITE_KEYWORDS:
            self.emit(
                DatabasePatternType.WRITE_IN_LOOP,
                node,
                "execute " + keyword,
                receiver,
            )

        elif keyword == "INSERT":
            self.emit(
                DatabasePatternType.INDIVIDUAL_INSERT,
                node,
                "execute INSERT",
                receiver,
            )

    def visit_Call(self, node):
        if not isinstance(node.func, ast.Attribute):
            self.generic_visit(node)
            return

        method = node.func.attr

        receiver_node = node.func.value

        if not self.is_database_receiver(
            receiver_node
        ):
            self.generic_visit(node)
            return

        receiver_parts = self.expression_parts(
            receiver_node
        )

        receiver = ".".join(receiver_parts) or None

        if method in DATABASE_BULK_METHODS:
            self.generic_visit(node)
            return

        if method == "execute":
            self.analyze_execute(
                node,
                receiver,
            )

        elif method == "commit":
            if self.loop_depth > 0:
                self.emit(
                    DatabasePatternType.REPEATED_COMMIT,
                    node,
                    method,
                    receiver,
                )

        elif method in DATABASE_INSERT_METHODS:
            if self.loop_depth > 0:
                self.emit(
                    DatabasePatternType.INDIVIDUAL_INSERT,
                    node,
                    method,
                    receiver,
                )

        elif method in DATABASE_WRITE_METHODS:
            if self.loop_depth > 0:
                self.emit(
                    DatabasePatternType.WRITE_IN_LOOP,
                    node,
                    method,
                    receiver,
                )

        elif method in DATABASE_READ_METHODS:
            if self.loop_depth > 0:
                self.emit(
                    DatabasePatternType.N_PLUS_ONE,
                    node,
                    method,
                    receiver,
                )

            if (
                method in {"all", "fetchall"}
                and not self.has_result_bound(
                    receiver_node
                )
            ):
                self.emit(
                    DatabasePatternType.UNBOUNDED_RETRIEVAL,
                    node,
                    method,
                    receiver,
                )

        self.generic_visit(node)

    def visit_loop_body(self, node):
        self.loop_depth += 1

        try:
            for statement in node.body:
                self.visit(statement)

        finally:
            self.loop_depth -= 1

        for statement in node.orelse:
            self.visit(statement)

    def visit_For(self, node):
        self.visit(node.iter)

        self.visit_loop_body(node)

    def visit_AsyncFor(self, node):
        self.visit_For(node)

    def visit_While(self, node):
        self.loop_depth += 1

        try:
            self.visit(node.test)

            for statement in node.body:
                self.visit(statement)

        finally:
            self.loop_depth -= 1

        for statement in node.orelse:
            self.visit(statement)

    def visit_comprehension(self, node):
        original_depth = self.loop_depth

        try:
            for generator in node.generators:
                self.visit(generator.iter)

                self.loop_depth += 1

                for condition in generator.ifs:
                    self.visit(condition)

            if isinstance(node, ast.DictComp):
                self.visit(node.key)
                self.visit(node.value)

            else:
                self.visit(node.elt)

        finally:
            self.loop_depth = original_depth

    visit_ListComp = visit_comprehension
    visit_SetComp = visit_comprehension
    visit_DictComp = visit_comprehension

    def visit_GeneratorExp(self, node):
        original_depth = self.loop_depth

        self.loop_depth = 0

        try:
            self.visit_comprehension(node)

        finally:
            self.loop_depth = original_depth

    def visit_FunctionDef(self, node):
        original_depth = self.loop_depth

        self.loop_depth = 0

        try:
            for statement in node.body:
                self.visit(statement)

        finally:
            self.loop_depth = original_depth

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Lambda(self, node):
        original_depth = self.loop_depth

        self.loop_depth = 0

        try:
            self.visit(node.body)

        finally:
            self.loop_depth = original_depth


class DatabasePerformanceAnalyzer:

    def analyze(
        self,
        tree: ast.AST,
    ) -> list[DatabasePattern]:

        visitor = DatabasePerformanceVisitor()

        visitor.database_imports = (
            visitor.discover_database_imports(tree)
        )

        visitor.visit(tree)

        if visitor.truncated:
            raise RuntimeError(
                "Database performance pattern limit reached"
            )

        unique_patterns = {}

        for pattern in visitor.patterns:
            key = (
                pattern.pattern_type,
                pattern.line_number,
                pattern.column,
                pattern.operation,
                pattern.receiver,
            )

            unique_patterns.setdefault(
                key,
                pattern,
            )

        return sorted(
            unique_patterns.values(),
            key=lambda pattern: (
                pattern.line_number,
                pattern.column,
                pattern.pattern_type.value,
                pattern.operation,
            ),
        )