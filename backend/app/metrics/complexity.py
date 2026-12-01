import ast

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ComplexityMetrics:

    cyclomatic_complexity: int

    cognitive_complexity: int

class CyclomaticComplexityVisitor(ast.NodeVisitor):

    def __init__(self):

        self.complexity = 1

    def visit_If(self, node):

        self.complexity += 1

        self.generic_visit(node)

    def visit_IfExp(self, node):

        self.complexity += 1

        self.generic_visit(node)

    def visit_For(self, node):

        self.complexity += 1

        self.generic_visit(node)

    def visit_AsyncFor(self, node):

        self.complexity += 1

        self.generic_visit(node)

    def visit_While(self, node):

        self.complexity += 1

        self.generic_visit(node)

    def visit_ExceptHandler(self, node):

        self.complexity += 1

        self.generic_visit(node)

    def visit_BoolOp(self, node):

        self.complexity += (
            len(node.values) - 1
        )

        self.generic_visit(node)

    def visit_Assert(self, node):

        self.complexity += 1

        self.generic_visit(node)

    def visit_comprehension(self, node):

        self.complexity += 1

        self.complexity += len(node.ifs)

        self.generic_visit(node)

    def visit_Match(self, node):

        self.visit(node.subject)

        for case in node.cases:

            is_default = (
                isinstance(
                    case.pattern,
                    ast.MatchAs
                )
                and case.pattern.pattern is None
                and case.guard is None
            )

            if not is_default:

                self.complexity += 1

            if case.guard is not None:

                self.complexity += 1

            self.visit(case)

    def visit_FunctionDef(self, node):

        return

    def visit_AsyncFunctionDef(self, node):

        return

    def visit_ClassDef(self, node):

        return

    def visit_Lambda(self, node):

        return

class CognitiveComplexityVisitor(ast.NodeVisitor):

    def __init__(self):

        self.complexity = 0

        self.nesting = 0

    def _visit_statements(self, statements):

        for statement in statements:

            self.visit(statement)

    def _visit_nested(self, statements):

        self.nesting += 1

        try:

            self._visit_statements(statements)

        finally:

            self.nesting -= 1

    def _visit_if(self, node, is_elif=False):

        if is_elif:

            self.complexity += 1

        else:

            self.complexity += 1 + self.nesting

        self.visit(node.test)

        self._visit_nested(node.body)

        if (
            len(node.orelse) == 1
            and isinstance(
                node.orelse[0],
                ast.If
            )
            and node.orelse[0].col_offset
            == node.col_offset
        ):

            self._visit_if(
                node.orelse[0],
                is_elif=True
            )

        elif node.orelse:

            self.complexity += 1

            self._visit_nested(node.orelse)

    def visit_If(self, node):

        self._visit_if(node)

    def _visit_loop(self, node):

        self.complexity += 1 + self.nesting

        if isinstance(
            node,
            (ast.For, ast.AsyncFor)
        ):

            self.visit(node.target)

            self.visit(node.iter)

        else:

            self.visit(node.test)

        self._visit_nested(node.body)

        if node.orelse:

            self.complexity += 1

            self._visit_nested(node.orelse)

    def visit_For(self, node):

        self._visit_loop(node)

    def visit_AsyncFor(self, node):

        self._visit_loop(node)

    def visit_While(self, node):

        self._visit_loop(node)

    def visit_ExceptHandler(self, node):

        self.complexity += 1 + self.nesting

        if node.type is not None:

            self.visit(node.type)

        self._visit_nested(node.body)

    def visit_IfExp(self, node):

        self.complexity += 1 + self.nesting

        self.visit(node.test)

        self._visit_nested([
            node.body,
            node.orelse
        ])

    def _visit_boolean_sequence(
        self,
        node,
        parent_operator=None
    ):

        operator = type(node.op)

        if operator != parent_operator:

            self.complexity += 1

        for value in node.values:

            if isinstance(value, ast.BoolOp):

                self._visit_boolean_sequence(
                    value,
                    operator
                )

            else:

                self.visit(value)

    def visit_BoolOp(self, node):

        self._visit_boolean_sequence(node)

    def visit_Match(self, node):

        self.complexity += 1 + self.nesting

        self.visit(node.subject)

        for case in node.cases:

            self.visit(case.pattern)

            if case.guard is not None:

                self.complexity += 1

                self.visit(case.guard)

            self._visit_nested(case.body)

    def visit_comprehension(self, node):

        self.complexity += 1 + self.nesting

        self.visit(node.target)

        self.visit(node.iter)

        for condition in node.ifs:

            self.complexity += 1

            self.visit(condition)

    def visit_FunctionDef(self, node):

        return

    def visit_AsyncFunctionDef(self, node):

        return

    def visit_ClassDef(self, node):

        return

    def visit_Lambda(self, node):

        return

class ComplexityCalculator:

    def calculate(
        self,
        node: ast.FunctionDef | ast.AsyncFunctionDef
    ) -> ComplexityMetrics:

        if not isinstance(
            node,
            (ast.FunctionDef, ast.AsyncFunctionDef)
        ):

            raise TypeError(
                "Expected a Python function node"
            )

        cyclomatic = CyclomaticComplexityVisitor()

        cognitive = CognitiveComplexityVisitor()

        for statement in node.body:

            cyclomatic.visit(statement)

            cognitive.visit(statement)

        return ComplexityMetrics(
            cyclomatic_complexity=(
                cyclomatic.complexity
            ),
            cognitive_complexity=(
                cognitive.complexity
            )
        )