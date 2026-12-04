import ast

from dataclasses import dataclass
from enum import Enum

from app.core.performance_policy import (
    FILE_RESOURCE_FACTORIES,
    DATABASE_RESOURCE_FACTORIES,
    HTTP_RESOURCE_FACTORIES,
    ASYNC_RESOURCE_CLEANUP,
    COLLECTION_COPY_CONSTRUCTORS,
    LARGE_ALLOCATION_THRESHOLD,
    MAX_RESOURCE_PATTERNS_PER_FILE,
)


from app.metrics.scoped_names import ScopedNameVisitor


class ResourcePatternType(str, Enum):
    UNCLOSED_FILE = "unclosed_file"
    UNCLOSED_CONNECTION = "unclosed_connection"
    UNMANAGED_HTTP_CLIENT = "unmanaged_http_client"
    EXCESSIVE_ALLOCATION = "excessive_allocation"
    REDUNDANT_COPY = "redundant_copy"
    FULL_FILE_READ = "full_file_read"


@dataclass(frozen=True, slots=True)
class ResourcePattern:
    pattern_type: ResourcePatternType
    line_number: int
    column: int
    end_line: int
    operation: str
    symbol: str | None = None
    observed_value: int | None = None


@dataclass(frozen=True, slots=True)
class ResourceBinding:
    name: str
    factory: str
    pattern_type: ResourcePatternType
    node: ast.Call


class ResourceAnalysisVisitor(ScopedNameVisitor):

    def __init__(self):
        self.patterns: list[ResourcePattern] = []
        super().__init__()
        self.awaited_call = None
        self.active_resources: dict[
            str, frozenset[ResourceBinding]
        ] = {}
        self.managed_files: set[str] = set()
        self.truncated = False

    def emit(
        self,
        pattern_type,
        node,
        operation,
        symbol=None,
        observed_value=None,
    ):
        if (
            len(self.patterns)
            >= MAX_RESOURCE_PATTERNS_PER_FILE
        ):
            self.truncated = True
            return

        self.patterns.append(
            ResourcePattern(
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
                operation=operation,
                symbol=symbol,
                observed_value=observed_value,
            )
        )

    def classify_factory(self, node):
        if not isinstance(node, ast.Call):
            return None

        factory = self.resolve_name(node.func)

        if factory in FILE_RESOURCE_FACTORIES:
            return (
                factory,
                ResourcePatternType.UNCLOSED_FILE,
            )

        if factory in DATABASE_RESOURCE_FACTORIES:
            return (
                factory,
                ResourcePatternType.UNCLOSED_CONNECTION,
            )

        if factory in HTTP_RESOURCE_FACTORIES:
            return (
                factory,
                ResourcePatternType.UNMANAGED_HTTP_CLIENT,
            )

        return None

    def report_resource(self, binding):
        self.emit(
            binding.pattern_type,
            binding.node,
            binding.factory,
            binding.name,
        )

    def finish_scope(self):
        for bindings in self.active_resources.values():
            for binding in bindings:
                self.report_resource(binding)

        self.active_resources.clear()

    def bind_resource(self, name, value):
        previous = self.active_resources.pop(
            name, None
        )

        for binding in previous or ():
            self.report_resource(binding)

        self.managed_files.discard(name)

        classification = self.classify_factory(
            value
        )

        if classification is None:
            return

        factory, pattern_type = classification

        self.active_resources[name] = frozenset({ResourceBinding(
            name=name,
            factory=factory,
            pattern_type=pattern_type,
            node=value,
        )})

    def visit_Assign(self, node):
        self.visit(node.value)

        value = node.value

        if isinstance(value, ast.Await):
            value = value.value

        # Multiple-target aliases are not tracked.
        if (
            len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
        ):
            self.bind_resource(
                node.targets[0].id,
                value,
            )

        for target in node.targets:
            self.visit(target)

    def visit_AnnAssign(self, node):
        if node.value is None:
            return

        self.visit(node.value)

        value = node.value

        if isinstance(value, ast.Await):
            value = value.value

        if isinstance(node.target, ast.Name):
            self.bind_resource(
                node.target.id,
                value,
            )

        self.visit(node.target)

    def visit_Return(self, node):
        if node.value is not None:
            self.visit(node.value)

        # A directly returned resource may transfer
        # ownership to the caller.
        if isinstance(node.value, ast.Name):
            self.active_resources.pop(
                node.value.id,
                None,
            )

    def visit_Delete(self, node):
        for target in node.targets:
            if isinstance(target, ast.Name):
                bindings = self.active_resources.pop(
                    target.id,
                    None,
                )

                self.visit(target)
                for binding in bindings or ():
                    self.report_resource(binding)

                self.managed_files.discard(
                    target.id
                )

    def is_file_resource(self, name):
        if name in self.managed_files:
            return True

        return any(
            binding.pattern_type == ResourcePatternType.UNCLOSED_FILE
            for binding in self.active_resources.get(name, ())
        )

    @staticmethod
    def is_unbounded_read(node):
        if not node.args and not node.keywords:
            return True

        size = None

        if node.args:
            size = node.args[0]

        else:
            for keyword in node.keywords:
                if keyword.arg == "size":
                    size = keyword.value
                    break

        if isinstance(size, ast.Constant):
            return (
                type(size.value) is int
                and size.value < 0
            )

        return (
            isinstance(size, ast.UnaryOp)
            and isinstance(size.op, ast.USub)
            and isinstance(size.operand, ast.Constant)
            and type(size.operand.value) is int
            and size.operand.value > 0
        )

    def analyze_copy(self, node):
        outer = self.resolve_name(node.func)

        if outer not in COLLECTION_COPY_CONSTRUCTORS:
            return

        if len(node.args) != 1 or node.keywords:
            return

        inner = node.args[0]

        if not isinstance(inner, ast.Call):
            return

        inner_name = self.resolve_name(inner.func)

        if inner_name != outer:
            return

        self.emit(
            ResourcePatternType.REDUNDANT_COPY,
            node,
            f"{outer}({outer}(...))",
        )

    def visit_Await(self, node):
        previous = self.awaited_call
        self.awaited_call = node.value
        try:
            self.visit(node.value)
        finally:
            self.awaited_call = previous

    def visit_Lambda(self, node):
        # Creating a callback does not execute its body or close its resources.
        self.visit(node.args)

    def visit_Call(self, node):
        self.analyze_copy(node)

        if isinstance(node.func, ast.Attribute):
            receiver = node.func.value
            method = node.func.attr

            if isinstance(receiver, ast.Name):
                name = receiver.id

                if method in {"close", "aclose"} and not node.args and not node.keywords:
                    remaining = set()
                    for binding in self.active_resources.get(name, ()):
                        async_method = ASYNC_RESOURCE_CLEANUP.get(binding.factory)
                        closes = (method == async_method and self.awaited_call is node
                                  if async_method else method == "close")
                        if not closes:
                            remaining.add(binding)
                    if remaining:
                        self.active_resources[name] = frozenset(remaining)
                    else:
                        self.active_resources.pop(name, None)

                elif (
                    method == "read"
                    and self.is_file_resource(name)
                    and self.is_unbounded_read(node)
                ):
                    self.emit(
                        ResourcePatternType.FULL_FILE_READ,
                        node,
                        "read without size bound",
                        name,
                    )

            elif (
                method == "read"
                and isinstance(receiver, ast.Call)
            ):
                classification = (
                    self.classify_factory(receiver)
                )

                if (
                    classification is not None
                    and classification[1]
                    == ResourcePatternType.UNCLOSED_FILE
                    and self.is_unbounded_read(node)
                ):
                    self.emit(
                        ResourcePatternType.FULL_FILE_READ,
                        node,
                        "read without size bound",
                    )

        self.generic_visit(node)

    @staticmethod
    def collection_size(node):
        if isinstance(
            node,
            (ast.List, ast.Tuple),
        ):
            if any(
                isinstance(item, ast.Starred)
                for item in node.elts
            ):
                return None

            return len(node.elts)

        return None

    @staticmethod
    def positive_integer(node):
        if (
            isinstance(node, ast.Constant)
            and type(node.value) is int
            and node.value > 0
        ):
            return node.value

        return None

    def visit_BinOp(self, node):
        if isinstance(node.op, ast.Mult):
            size = self.collection_size(
                node.left
            )

            multiplier = self.positive_integer(
                node.right
            )

            if size is None:
                size = self.collection_size(
                    node.right
                )

                multiplier = self.positive_integer(
                    node.left
                )

            if (
                size is not None
                and multiplier is not None
            ):
                count = size * multiplier

                if count >= LARGE_ALLOCATION_THRESHOLD:
                    # Bound reported values for safe
                    # serialization of very large integers.
                    reported_count = min(
                        count,
                        10**18,
                    )

                    self.emit(
                        ResourcePatternType.EXCESSIVE_ALLOCATION,
                        node,
                        "large collection repetition",
                        observed_value=reported_count,
                    )

        self.generic_visit(node)

    def visit_With(self, node):
        previous_managed = (
            self.managed_files.copy()
        )

        for item in node.items:
            self.visit(item.context_expr)

            if isinstance(item.context_expr, ast.Name):
                name = item.context_expr.id
                bindings = self.active_resources.get(name, ())
                if bindings and all(
                    binding.factory not in {"sqlite3.connect", "psycopg2.connect"}
                    and (binding.factory in ASYNC_RESOURCE_CLEANUP)
                    == isinstance(node, ast.AsyncWith)
                    for binding in bindings
                ):
                    if self.is_file_resource(name):
                        self.managed_files.add(name)
                        if isinstance(item.optional_vars, ast.Name):
                            self.managed_files.add(item.optional_vars.id)
                    self.active_resources.pop(name)
                    continue

            if not isinstance(
                item.optional_vars,
                ast.Name,
            ):
                continue

            name = item.optional_vars.id

            previous = self.active_resources.pop(
                name,
                None,
            )

            for binding in previous or ():
                self.report_resource(binding)

            self.managed_files.discard(name)

            classification = self.classify_factory(
                item.context_expr
            )

            if classification is None:
                continue

            factory, pattern_type = classification

            if (
                pattern_type
                == ResourcePatternType.UNCLOSED_FILE
            ):
                self.managed_files.add(name)

            # sqlite3.Connection's context manager
            # handles transactions, not connection closure.
            elif factory in {"sqlite3.connect", "psycopg2.connect"}:
                self.active_resources[name] = frozenset({
                    ResourceBinding(
                        name=name,
                        factory=factory,
                        pattern_type=pattern_type,
                        node=item.context_expr,
                    )
                })

        try:
            for statement in node.body:
                self.visit(statement)

        finally:
            self.managed_files = previous_managed

    visit_AsyncWith = visit_With

    def visit_If(self, node):
        self.visit(node.test)

        original = self.active_resources.copy()
        original_managed = self.managed_files.copy()

        for statement in node.body:
            self.visit(statement)

        body_resources = self.active_resources.copy()

        self.active_resources = original.copy()
        self.managed_files = original_managed.copy()

        for statement in node.orelse:
            self.visit(statement)

        else_resources = self.active_resources.copy()

        # A resource still open on either branch
        # remains a potential cleanup problem.
        self.active_resources = self.merge_resources(body_resources, else_resources)

        self.managed_files = original_managed

    @staticmethod
    def merge_resources(*branches):
        merged = {}
        for resources in branches:
            for name, bindings in resources.items():
                merged[name] = merged.get(name, frozenset()) | bindings
        return merged

    def visit_Try(self, node):
        before = self.active_resources.copy()
        for statement in node.body:
            self.visit(statement)
        exceptional = self.merge_resources(before, self.active_resources)
        for statement in node.orelse:
            self.visit(statement)
        branches = [self.active_resources.copy()]
        for handler in node.handlers:
            self.active_resources = exceptional.copy()
            self.visit(handler)
            branches.append(self.active_resources.copy())
        self.active_resources = self.merge_resources(*branches)
        for statement in node.finalbody:
            self.visit(statement)

    visit_TryStar = visit_Try

    def visit_For(self, node):
        before = self.active_resources.copy()
        for field, value in ast.iter_fields(node):
            if field == "orelse":
                continue
            if isinstance(value, ast.AST):
                self.visit(value)
            elif isinstance(value, list):
                for item in value:
                    self.visit(item)
        self.active_resources = self.merge_resources(before, self.active_resources)
        for statement in node.orelse:
            self.visit(statement)

    visit_AsyncFor = visit_For
    visit_While = visit_For

    def visit_isolated_scope(self, node):
        previous_resources = self.active_resources
        previous_managed = self.managed_files

        self.active_resources = {}
        self.managed_files = set()

        try:
            for statement in node.body:
                self.visit(statement)

            self.finish_scope()

        finally:
            self.active_resources = previous_resources
            self.managed_files = previous_managed

    def visit_FunctionDef(self, node):
        self.names[node.name] = None
        with self.nested_scope(node):
            self.visit_isolated_scope(node)

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node):
        self.names[node.name] = None
        with self.nested_scope(node):
            self.visit_isolated_scope(node)


class ResourceAnalyzer:

    def analyze(
        self,
        tree: ast.AST,
    ) -> list[ResourcePattern]:

        visitor = ResourceAnalysisVisitor()

        visitor.visit(tree)
        visitor.finish_scope()

        if visitor.truncated:
            raise RuntimeError(
                "Resource analysis pattern limit reached"
            )

        unique = {}

        for pattern in visitor.patterns:
            key = (
                pattern.pattern_type,
                pattern.line_number,
                pattern.column,
                pattern.symbol,
            )

            unique.setdefault(key, pattern)

        return sorted(
            unique.values(),
            key=lambda pattern: (
                pattern.line_number,
                pattern.column,
                pattern.pattern_type.value,
                pattern.symbol or "",
            ),
        )
