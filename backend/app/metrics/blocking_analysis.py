"""Identify synchronous calls executed directly in a Python coroutine."""

import ast

from app.core.performance_policy import MAX_PERFORMANCE_AST_NODES
from app.metrics.scoped_names import ScopedNameVisitor


HTTP_METHODS = ("get", "post", "put", "patch", "delete", "head", "options", "request")
DB_FACTORIES = ("sqlite3.connect", "psycopg.connect", "psycopg2.connect", "pymysql.connect")
CALLS_BY_RULE = {
    "PERF-018": {"time.sleep"},
    "PERF-019": {"urllib.request.urlopen"} | {
        f"{owner}.{method}"
        for owner in ("requests", "httpx", "requests.Session()", "httpx.Client()")
        for method in HTTP_METHODS
    },
    "PERF-020": {
        "subprocess.run", "subprocess.call", "subprocess.check_call",
        "subprocess.check_output", "subprocess.Popen().wait",
        "subprocess.Popen().communicate", "os.system",
    },
    "PERF-021": {"open", "builtins.open", "io.open"} | {
        f"pathlib.Path().{method}"
        for method in ("open", "read_text", "read_bytes", "write_text", "write_bytes")
    },
    "PERF-022": set(DB_FACTORIES) | {
        f"{factory}(){suffix}.{method}"
        for factory in DB_FACTORIES
        for suffix in ("", ".cursor()")
        for method in ("execute", "executemany", "fetchone", "fetchall", "fetchmany",
                       "commit", "rollback")
    },
    "PERF-023": {"socket.create_connection", "socket.getaddrinfo", "threading.Event().wait",
                 "threading.Thread().join", "queue.Queue().join"},
}


class BlockingCallVisitor(ScopedNameVisitor):
    def __init__(self, targets):
        super().__init__()
        self.targets = targets
        self.in_async = False
        self.calls = []
        self.visited = 0

    def visit(self, node):
        self.visited += 1
        if self.visited > MAX_PERFORMANCE_AST_NODES:
            raise ValueError("Async operation analysis node limit reached")
        return super().visit(node)

    def resolve_name(self, node):
        if isinstance(node, ast.Call):
            factory = super().resolve_name(node.func)
            return f"{factory}()" if factory else None
        return super().resolve_name(node)

    def visit_Assign(self, node):
        self.visit(node.value)
        resolved = self.resolve_name(node.value)
        for target in node.targets:
            self.visit(target)
            if isinstance(target, ast.Name):
                self.names[target.id] = resolved

    def visit_AnnAssign(self, node):
        if node.value is not None:
            self.visit(node.value)
            self.visit(node.target)
            if isinstance(node.target, ast.Name):
                self.names[node.target.id] = self.resolve_name(node.value)

    def visit_With(self, node):
        for item in node.items:
            self.visit(item.context_expr)
            if item.optional_vars is not None:
                self.visit(item.optional_vars)
                if isinstance(item.optional_vars, ast.Name):
                    self.names[item.optional_vars.id] = self.resolve_name(item.context_expr)
        for stmt in node.body:
            self.visit(stmt)

    visit_AsyncWith = visit_With

    def visit_FunctionDef(self, node):
        # Decorators and defaults execute in the defining scope.
        for expression in [*node.decorator_list, *node.args.defaults, *node.args.kw_defaults]:
            if expression is not None:
                self.visit(expression)
        self.names[node.name] = None
        outer_async = self.in_async
        with self.nested_scope(node):
            self.in_async = isinstance(node, ast.AsyncFunctionDef)
            for stmt in node.body:
                self.visit(stmt)
        self.in_async = outer_async

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node):
        for expr in [*node.bases, *node.decorator_list, *node.keywords]:
            self.visit(expr)
        with self.nested_scope(node):
            for stmt in node.body:
                self.visit(stmt)
        self.names[node.name] = None

    def visit_Lambda(self, node):
        # Passing a callable to an executor does not run its body here.
        for expr in [*node.args.defaults, *node.args.kw_defaults]:
            if expr is not None:
                self.visit(expr)

    def visit_ListComp(self, node):
        with self.nested_scope(node):
            for generator in node.generators:
                self.visit(generator.iter)
                self.visit(generator.target)
                for expr in generator.ifs:
                    self.visit(expr)
            if isinstance(node, ast.DictComp):
                self.visit(node.key)
                self.visit(node.value)
            else:
                self.visit(node.elt)

    visit_SetComp = visit_ListComp
    visit_DictComp = visit_ListComp

    def visit_GeneratorExp(self, node):
        # Only the outermost iterable is evaluated on generator creation.
        self.visit(node.generators[0].iter)

    def visit_Call(self, node):
        if self.in_async:
            operation = self.resolve_name(node.func)
            if operation in self.targets:
                self.calls.append((node, operation))
            if isinstance(node.func, ast.Lambda):
                with self.nested_scope(node.func):
                    self.visit(node.func.body)
        self.generic_visit(node)
