import ast

from dataclasses import dataclass

from app.core.security_policy import (
    MAX_ASSIGNMENT_RESOLUTION_DEPTH
)


@dataclass(frozen=True, slots=True)
class AssignmentBinding:

    expression: ast.AST

    bindings: dict[str, "AssignmentBinding"]


@dataclass(frozen=True, slots=True)
class TrackedCall:

    node: ast.Call

    bindings: dict[str, AssignmentBinding]


class AssignmentTracker:

    @staticmethod
    def resolve(
        expression: ast.AST,
        bindings: dict[str, AssignmentBinding]
    ) -> ast.AST:

        visited = set()

        current = expression

        current_bindings = bindings

        for _ in range(MAX_ASSIGNMENT_RESOLUTION_DEPTH):

            if not isinstance(current, ast.Name):
                return current

            binding = current_bindings.get(current.id)

            if binding is None:
                return current

            identity = id(binding)

            if identity in visited:
                return current

            visited.add(identity)

            current = binding.expression

            current_bindings = binding.bindings

        return current

    @staticmethod
    def _expression_calls(expression):

        if expression is None:
            return

        if isinstance(expression, ast.Call):
            yield expression

        if isinstance(expression, (
            ast.Lambda,
            ast.ListComp,
            ast.SetComp,
            ast.DictComp,
            ast.GeneratorExp
        )):
            return

        for child in ast.iter_child_nodes(expression):

            yield from AssignmentTracker._expression_calls(
                child
            )

    def _track_expression(
        self,
        expression,
        bindings,
        calls
    ):

        for call in self._expression_calls(expression):

            calls.append(
                TrackedCall(
                    node=call,
                    bindings=dict(bindings)
                )
            )

    @staticmethod
    def _invalidate_targets(target, bindings):

        for node in ast.walk(target):

            if isinstance(node, ast.Name):

                bindings.pop(node.id, None)

    def _walk_block(self, statements, bindings, calls):

        for statement in statements:

            if isinstance(statement, ast.Assign):

                self._track_expression(
                    statement.value,
                    bindings,
                    calls
                )

                previous = dict(bindings)

                for target in statement.targets:

                    self._invalidate_targets(
                        target,
                        bindings
                    )

                    if isinstance(target, ast.Name):

                        bindings[target.id] = AssignmentBinding(
                            expression=statement.value,
                            bindings=previous
                        )

            elif isinstance(statement, ast.AnnAssign):

                self._track_expression(
                    statement.value,
                    bindings,
                    calls
                )

                previous = dict(bindings)

                self._invalidate_targets(
                    statement.target,
                    bindings
                )

                if (
                    isinstance(statement.target, ast.Name)
                    and statement.value is not None
                ):

                    bindings[statement.target.id] = (
                        AssignmentBinding(
                            expression=statement.value,
                            bindings=previous
                        )
                    )

            elif isinstance(statement, ast.Expr):

                self._track_expression(
                    statement.value,
                    bindings,
                    calls
                )

            elif isinstance(statement, ast.Return):

                self._track_expression(
                    statement.value,
                    bindings,
                    calls
                )

            elif isinstance(statement, (
                ast.FunctionDef,
                ast.AsyncFunctionDef,
                ast.ClassDef
            )):

                bindings.pop(statement.name, None)

                self._walk_block(
                    statement.body,
                    {},
                    calls
                )

            else:

                # Complex control flow is not resolved.
                # Discover calls without propagating
                # potentially incorrect bindings.

                self._track_expression(
                    statement,
                    {},
                    calls
                )

                bindings.clear()

    def discover(
        self,
        tree: ast.Module
    ) -> list[TrackedCall]:

        if not isinstance(tree, ast.Module):

            raise TypeError(
                "Expected a Python module AST"
            )

        calls = []

        self._walk_block(
            tree.body,
            {},
            calls
        )

        return sorted(
            calls,
            key=lambda item: (
                item.node.lineno,
                item.node.col_offset
            )
        )