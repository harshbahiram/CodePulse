"""Resolve imported call targets within a lexical scope during AST traversal."""

import ast
from contextlib import contextmanager


class ScopedNameVisitor(ast.NodeVisitor):
    def __init__(self):
        self.names: dict[str, str | None] = {}

    def resolve_name(self, node):
        if isinstance(node, ast.Name):
            return self.names.get(node.id, node.id if node.id in {
                "open", "list", "tuple", "set", "dict"
            } else None)
        if isinstance(node, ast.Attribute):
            parent = self.resolve_name(node.value)
            if parent:
                return f"{parent}.{node.attr}"
        return None

    def visit_Import(self, node):
        for alias in node.names:
            root = alias.name.split(".")[0]
            self.names[alias.asname or root] = alias.name if alias.asname else root

    def visit_ImportFrom(self, node):
        for alias in node.names:
            self.names[alias.asname or alias.name] = (
                f"{node.module}.{alias.name}" if not node.level else None
            )

    def visit_Name(self, node):
        if isinstance(node.ctx, (ast.Store, ast.Del)):
            self.names[node.id] = None

    @contextmanager
    def nested_scope(self, node):
        outer = self.names
        self.names = outer.copy()
        try:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                # Local assignments shadow globals even before their first use.
                pending = list(ast.iter_child_nodes(node))
                while pending:
                    child = pending.pop()
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        self.names[child.name] = None
                        continue
                    if isinstance(child, (ast.Lambda, ast.ListComp, ast.SetComp,
                                          ast.DictComp, ast.GeneratorExp)):
                        continue
                    if isinstance(child, ast.arg):
                        self.names[child.arg] = None
                    elif isinstance(child, ast.Name):
                        self.visit_Name(child)
                    elif isinstance(child, ast.alias):
                        self.names[child.asname or child.name.split(".")[0]] = None
                    pending.extend(ast.iter_child_nodes(child))
            yield
        finally:
            self.names = outer
