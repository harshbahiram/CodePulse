import ast

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ControlFlowMetrics:

    max_nesting_depth: int

    total_return_statements: int

    deepest_line: int | None

class ControlFlowVisitor(ast.NodeVisitor):

    def __init__(self):

        self.current_depth = 0

        self.max_depth = 0

        self.return_count = 0

        self.deepest_line = None

    def _visit_block(self, statements):

        for statement in statements:

            self.visit(statement)

    def _visit_nested(self, node, statements):

        self.current_depth += 1

        try:

            if self.current_depth > self.max_depth:

                self.max_depth = self.current_depth

                self.deepest_line = node.lineno

            self._visit_block(statements)

        finally:

            self.current_depth -= 1

    def visit_Return(self, node):

        self.return_count += 1

        self.generic_visit(node)

    def visit_If(self, node):

        self._visit_nested(
            node,
            node.body
        )

        if (
            len(node.orelse) == 1

            and isinstance(
                node.orelse[0],
                ast.If
            )

            and node.orelse[0].col_offset
            == node.col_offset
        ):

            # An elif does not increase nesting.
            self.visit(node.orelse[0])

        elif node.orelse:

            self._visit_nested(
                node,
                node.orelse
            )

    def visit_For(self, node):

        self._visit_nested(
            node,
            node.body
        )

        if node.orelse:

            self._visit_nested(
                node,
                node.orelse
            )

    def visit_AsyncFor(self, node):

        self.visit_For(node)

    def visit_While(self, node):

        self.visit_For(node)

    def visit_With(self, node):

        self._visit_nested(
            node,
            node.body
        )

    def visit_AsyncWith(self, node):

        self.visit_With(node)

    def visit_Try(self, node):

        self._visit_nested(
            node,
            node.body
        )

        for handler in node.handlers:

            self._visit_nested(
                handler,
                handler.body
            )

        if node.orelse:

            self._visit_nested(
                node,
                node.orelse
            )

        if node.finalbody:

            self._visit_nested(
                node,
                node.finalbody
            )

    def visit_TryStar(self, node):

        self.visit_Try(node)

    def visit_Match(self, node):

        for case in node.cases:

            self._visit_nested(
                node,
                case.body
            )

    def visit_FunctionDef(self, node):

        # Nested functions are analyzed separately.
        return

    def visit_AsyncFunctionDef(self, node):

        return

    def visit_ClassDef(self, node):

        return

    def visit_Lambda(self, node):

        return

class ControlFlowCalculator:

    def calculate(
        self,
        node: ast.FunctionDef | ast.AsyncFunctionDef
    ) -> ControlFlowMetrics:

        if not isinstance(
            node,
            (ast.FunctionDef, ast.AsyncFunctionDef)
        ):

            raise TypeError(
                "Expected a Python function node"
            )

        visitor = ControlFlowVisitor()

        for statement in node.body:

            visitor.visit(statement)

        return ControlFlowMetrics(
            max_nesting_depth=visitor.max_depth,

            total_return_statements=(
                visitor.return_count
            ),

            deepest_line=visitor.deepest_line
        )

