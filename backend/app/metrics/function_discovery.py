import ast

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FunctionTarget:

    name: str

    qualified_name: str

    node: ast.FunctionDef | ast.AsyncFunctionDef

    is_async: bool


class FunctionDiscovery(ast.NodeVisitor):

    def __init__(self):

        self._scope = []

        self._functions = []

    def _visit_function(self, node):

        qualified_name = ".".join(
            [*self._scope, node.name]
        )

        self._functions.append(
            FunctionTarget(
                name=node.name,
                qualified_name=qualified_name,
                node=node,
                is_async=isinstance(
                    node,
                    ast.AsyncFunctionDef
                )
            )
        )

        self._scope.append(node.name)

        try:

            for statement in node.body:

                self.visit(statement)

        finally:

            self._scope.pop()

    def visit_FunctionDef(self, node):

        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node):

        self._visit_function(node)

    def visit_ClassDef(self, node):

        self._scope.append(node.name)

        try:

            for statement in node.body:

                self.visit(statement)

        finally:

            self._scope.pop()

    def discover(
        self,
        tree: ast.Module
    ) -> list[FunctionTarget]:

        self._scope = []

        self._functions = []

        self.visit(tree)

        return sorted(
            self._functions,
            key=lambda function: (
                function.node.lineno,
                function.qualified_name
            )
        )