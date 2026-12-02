import ast

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ClassTarget:

    name: str

    qualified_name: str

    node: ast.ClassDef


class ClassDiscovery(ast.NodeVisitor):

    def __init__(self):

        self._scope = []

        self._classes = []

    def visit_ClassDef(self, node):

        qualified_name = ".".join(
            [*self._scope, node.name]
        )

        self._classes.append(
            ClassTarget(
                name=node.name,
                qualified_name=qualified_name,
                node=node
            )
        )

        self._scope.append(node.name)

        try:

            for statement in node.body:

                self.visit(statement)

        finally:

            self._scope.pop()

    def _visit_function(self, node):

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

    def discover(
        self,
        tree: ast.Module
    ) -> list[ClassTarget]:

        self._scope = []

        self._classes = []

        self.visit(tree)

        return sorted(
            self._classes,
            key=lambda target: (
                target.node.lineno,
                target.qualified_name
            )
        )