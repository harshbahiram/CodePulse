import ast

from dataclasses import dataclass
from enum import Enum

from app.core.performance_policy import (
    MIN_NESTED_LOOP_DEPTH,
    HIGH_NESTED_LOOP_DEPTH,
    MAX_CONSTANT_LOOP_ITERATIONS,
    EXPENSIVE_COLLECTION_OPERATIONS,
    MAX_ALGORITHMIC_PATTERNS_PER_FILE,
)


class AlgorithmicPatternType(str, Enum):
    NESTED_LOOP = "nested_loop"
    EXCESSIVE_LOOP_NESTING = "excessive_loop_nesting"
    LINEAR_MEMBERSHIP = "linear_membership"
    REPEATED_SORTING = "repeated_sorting"
    REPEATED_COLLECTION_OPERATION = (
        "repeated_collection_operation"
    )
    STRING_CONCATENATION = "string_concatenation"


class CollectionKind(str, Enum):
    LIST = "list"
    TUPLE = "tuple"
    SET = "set"
    DICTIONARY = "dictionary"
    STRING = "string"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class AlgorithmicPattern:
    pattern_type: AlgorithmicPatternType
    line_number: int
    column: int
    end_line: int
    loop_depth: int
    operation: str
    symbol: str | None = None


class AlgorithmicAnalysisVisitor(ast.NodeVisitor):

    def __init__(self):
        self.patterns: list[AlgorithmicPattern] = []

        self.bindings: dict[str, CollectionKind] = {}

        self.loop_depth = 0
        self.variable_loop_depth = 0

        self.shadowed_names: set[str] = set()

        self.truncated = False

    @staticmethod
    def discover_shadowed_names(tree):
        names = set()

        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                if isinstance(
                    node.ctx,
                    (ast.Store, ast.Del),
                ):
                    names.add(node.id)

            elif isinstance(node, ast.arg):
                names.add(node.arg)

            elif isinstance(
                node,
                (
                    ast.FunctionDef,
                    ast.AsyncFunctionDef,
                    ast.ClassDef,
                ),
            ):
                names.add(node.name)

            elif isinstance(node, ast.Import):
                for alias in node.names:
                    names.add(
                        alias.asname
                        or alias.name.split(".")[0]
                    )

            elif isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    names.add(
                        alias.asname or alias.name
                    )

            elif isinstance(node, ast.ExceptHandler):
                if node.name:
                    names.add(node.name)

            elif isinstance(node, ast.MatchAs):
                if node.name:
                    names.add(node.name)

            elif isinstance(node, ast.MatchStar):
                if node.name:
                    names.add(node.name)

            elif isinstance(node, ast.MatchMapping):
                if node.rest:
                    names.add(node.rest)

        return names

    def emit(
        self,
        pattern_type,
        node,
        operation,
        symbol=None,
    ):
        if (
            len(self.patterns)
            >= MAX_ALGORITHMIC_PATTERNS_PER_FILE
        ):
            self.truncated = True
            return

        self.patterns.append(
            AlgorithmicPattern(
                pattern_type=pattern_type,
                line_number=getattr(
                    node,
                    "lineno",
                    1,
                ),
                column=getattr(
                    node,
                    "col_offset",
                    0,
                ),
                end_line=(
                    getattr(
                        node,
                        "end_lineno",
                        None,
                    )
                    or getattr(node, "lineno", 1)
                ),
                loop_depth=self.variable_loop_depth,
                operation=operation,
                symbol=symbol,
            )
        )

    def infer_collection_kind(self, node):
        if isinstance(
            node,
            (ast.List, ast.ListComp),
        ):
            return CollectionKind.LIST

        if isinstance(node, ast.Tuple):
            return CollectionKind.TUPLE

        if isinstance(
            node,
            (ast.Set, ast.SetComp),
        ):
            return CollectionKind.SET

        if isinstance(
            node,
            (ast.Dict, ast.DictComp),
        ):
            return CollectionKind.DICTIONARY

        if isinstance(node, ast.JoinedStr):
            return CollectionKind.STRING

        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
        ):
            return CollectionKind.STRING

        if isinstance(node, ast.Name):
            return self.bindings.get(
                node.id,
                CollectionKind.UNKNOWN,
            )

        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id
            not in self.shadowed_names
        ):
            constructors = {
                "list": CollectionKind.LIST,
                "tuple": CollectionKind.TUPLE,
                "set": CollectionKind.SET,
                "dict": CollectionKind.DICTIONARY,
                "str": CollectionKind.STRING,
            }

            return constructors.get(
                node.func.id,
                CollectionKind.UNKNOWN,
            )

        return CollectionKind.UNKNOWN

    def is_small_constant_iterable(self, node):
        if isinstance(
            node,
            (ast.List, ast.Tuple, ast.Set),
        ):
            return (
                len(node.elts)
                <= MAX_CONSTANT_LOOP_ITERATIONS
                and not any(
                    isinstance(element, ast.Starred)
                    for element in node.elts
                )
            )

        if isinstance(node, ast.Dict):
            return (
                len(node.keys)
                <= MAX_CONSTANT_LOOP_ITERATIONS
                and all(
                    key is not None
                    for key in node.keys
                )
            )

        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "range"
            and "range" not in self.shadowed_names
            and not node.keywords
            and 1 <= len(node.args) <= 3
        ):
            values = []

            for argument in node.args:
                if (
                    not isinstance(
                        argument,
                        ast.Constant,
                    )
                    or type(argument.value) is not int
                ):
                    return False

                values.append(argument.value)

            try:
                return (
                    len(range(*values))
                    <= MAX_CONSTANT_LOOP_ITERATIONS
                )

            except (ValueError, OverflowError):
                return False

        return False

    def invalidate_written_names(self, nodes):
        for statement in nodes:
            for node in ast.walk(statement):
                if (
                    isinstance(node, ast.Name)
                    and isinstance(
                        node.ctx,
                        (ast.Store, ast.Del),
                    )
                ):
                    self.bindings.pop(
                        node.id,
                        None,
                    )

    def bind_target(self, target, kind):
        if isinstance(target, ast.Name):
            self.bindings[target.id] = kind

        elif isinstance(
            target,
            (ast.Tuple, ast.List),
        ):
            for element in target.elts:
                self.bind_target(
                    element,
                    CollectionKind.UNKNOWN,
                )

        elif isinstance(target, ast.Starred):
            self.bind_target(
                target.value,
                CollectionKind.UNKNOWN,
            )

    def visit_Assign(self, node):
        self.visit(node.value)

        kind = self.infer_collection_kind(
            node.value
        )

        for target in node.targets:
            self.bind_target(target, kind)

    def visit_AnnAssign(self, node):
        if node.value is not None:
            self.visit(node.value)

            self.bind_target(
                node.target,
                self.infer_collection_kind(
                    node.value
                ),
            )

        else:
            self.bind_target(
                node.target,
                CollectionKind.UNKNOWN,
            )

    def visit_NamedExpr(self, node):
        self.visit(node.value)

        self.bind_target(
            node.target,
            self.infer_collection_kind(
                node.value
            ),
        )

    def visit_Delete(self, node):
        for target in node.targets:
            self.bind_target(
                target,
                CollectionKind.UNKNOWN,
            )

    def visit_AugAssign(self, node):
        kind = self.infer_collection_kind(
            node.target
        )

        if (
            self.loop_depth > 0
            and isinstance(node.op, ast.Add)
            and kind == CollectionKind.STRING
            and isinstance(node.target, ast.Name)
        ):
            self.emit(
                AlgorithmicPatternType.STRING_CONCATENATION,
                node,
                "string +=",
                node.target.id,
            )

        self.visit(node.value)

        if not (
            kind == CollectionKind.STRING
            and isinstance(node.op, ast.Add)
        ):
            self.bind_target(
                node.target,
                CollectionKind.UNKNOWN,
            )

    def visit_Compare(self, node):
        if self.loop_depth > 0:
            for operator, comparator in zip(
                node.ops,
                node.comparators,
            ):
                if not isinstance(
                    operator,
                    (ast.In, ast.NotIn),
                ):
                    continue

                kind = self.infer_collection_kind(
                    comparator
                )

                if kind not in {
                    CollectionKind.LIST,
                    CollectionKind.TUPLE,
                }:
                    continue

                symbol = (
                    comparator.id
                    if isinstance(
                        comparator,
                        ast.Name,
                    )
                    else None
                )

                self.emit(
                    AlgorithmicPatternType.LINEAR_MEMBERSHIP,
                    node,
                    "membership search",
                    symbol,
                )

        self.generic_visit(node)

    def visit_Call(self, node):
        if (
            self.loop_depth > 0
            and isinstance(node.func, ast.Name)
            and node.func.id
            not in self.shadowed_names
            and node.args
        ):
            operation = node.func.id

            if operation == "sorted":
                self.emit(
                    AlgorithmicPatternType.REPEATED_SORTING,
                    node,
                    operation,
                )

            elif (
                operation
                in EXPENSIVE_COLLECTION_OPERATIONS
            ):
                if (
                    operation not in {"min", "max"}
                    or len(node.args) == 1
                ):
                    self.emit(
                        AlgorithmicPatternType.REPEATED_COLLECTION_OPERATION,
                        node,
                        operation,
                    )

        self.generic_visit(node)

    def visit_loop(
        self,
        node,
        *,
        constant=False,
    ):
        previous_bindings = self.bindings.copy()

        self.loop_depth += 1

        if not constant:
            self.variable_loop_depth += 1

            if (
                self.variable_loop_depth
                == MIN_NESTED_LOOP_DEPTH
            ):
                self.emit(
                    AlgorithmicPatternType.NESTED_LOOP,
                    node,
                    "nested iteration",
                )

            elif (
                self.variable_loop_depth
                == HIGH_NESTED_LOOP_DEPTH
            ):
                self.emit(
                    AlgorithmicPatternType.EXCESSIVE_LOOP_NESTING,
                    node,
                    "deeply nested iteration",
                )

        try:
            if isinstance(
                node,
                (ast.For, ast.AsyncFor),
            ):
                self.bind_target(
                    node.target,
                    CollectionKind.UNKNOWN,
                )

            for statement in node.body:
                self.visit(statement)

        finally:
            self.loop_depth -= 1

            if not constant:
                self.variable_loop_depth -= 1

            self.bindings = previous_bindings

            self.invalidate_written_names(
                node.body
            )

            if isinstance(
                node,
                (ast.For, ast.AsyncFor),
            ):
                self.bind_target(
                    node.target,
                    CollectionKind.UNKNOWN,
                )

        for statement in node.orelse:
            self.visit(statement)

        self.invalidate_written_names(
            node.orelse
        )

    def visit_For(self, node):
        self.visit(node.iter)

        self.visit_loop(
            node,
            constant=self.is_small_constant_iterable(
                node.iter
            ),
        )

    def visit_AsyncFor(self, node):
        self.visit(node.iter)
        self.visit_loop(node)

    def visit_While(self, node):
        self.visit(node.test)
        self.visit_loop(node)

    def visit_If(self, node):
        self.visit(node.test)

        original = self.bindings.copy()

        for statement in node.body:
            self.visit(statement)

        body_bindings = self.bindings.copy()

        self.bindings = original.copy()

        for statement in node.orelse:
            self.visit(statement)

        else_bindings = self.bindings.copy()

        self.bindings = {
            name: kind
            for name, kind in body_bindings.items()
            if else_bindings.get(name) == kind
        }

    def visit_isolated_scope(self, node):
        previous_bindings = self.bindings

        previous_loop_depth = self.loop_depth

        previous_variable_depth = (
            self.variable_loop_depth
        )

        self.bindings = {}

        self.loop_depth = 0
        self.variable_loop_depth = 0

        try:
            for statement in node.body:
                self.visit(statement)

        finally:
            self.bindings = previous_bindings

            self.loop_depth = previous_loop_depth

            self.variable_loop_depth = (
                previous_variable_depth
            )

    def visit_FunctionDef(self, node):
        self.visit_isolated_scope(node)

        self.bindings.pop(node.name, None)

    def visit_AsyncFunctionDef(self, node):
        self.visit_FunctionDef(node)

    def visit_ClassDef(self, node):
        self.visit_isolated_scope(node)

        self.bindings.pop(node.name, None)

    def visit_Lambda(self, node):
        # Deferred execution must not inherit
        # the enclosing loop context.
        return

    def visit_Try(self, node):
        original = self.bindings.copy()

        for statement in node.body:
            self.visit(statement)

        self.bindings = original.copy()

        self.invalidate_written_names(
            node.body
        )

        for handler in node.handlers:
            before_handler = self.bindings.copy()

            for statement in handler.body:
                self.visit(statement)

            self.bindings = before_handler

            self.invalidate_written_names(
                handler.body
            )

        for statement in node.orelse:
            self.visit(statement)

        for statement in node.finalbody:
            self.visit(statement)

        self.invalidate_written_names(
            node.orelse + node.finalbody
        )

    visit_TryStar = visit_Try

    def visit_With(self, node):
        for item in node.items:
            self.visit(item.context_expr)

            if item.optional_vars is not None:
                self.bind_target(
                    item.optional_vars,
                    CollectionKind.UNKNOWN,
                )

        for statement in node.body:
            self.visit(statement)

    visit_AsyncWith = visit_With

    def visit_comprehension_expression(self, node):
        previous_bindings = self.bindings.copy()

        previous_loop_depth = self.loop_depth

        previous_variable_depth = (
            self.variable_loop_depth
        )

        try:
            for generator in node.generators:
                self.visit(generator.iter)

                self.loop_depth += 1

                if not self.is_small_constant_iterable(
                    generator.iter
                ):
                    self.variable_loop_depth += 1

                    if (
                        self.variable_loop_depth
                        == MIN_NESTED_LOOP_DEPTH
                    ):
                        self.emit(
                            AlgorithmicPatternType.NESTED_LOOP,
                            generator.iter,
                            "nested comprehension",
                        )

                    elif (
                        self.variable_loop_depth
                        == HIGH_NESTED_LOOP_DEPTH
                    ):
                        self.emit(
                            AlgorithmicPatternType.EXCESSIVE_LOOP_NESTING,
                            generator.iter,
                            "deeply nested comprehension",
                        )

                self.bind_target(
                    generator.target,
                    CollectionKind.UNKNOWN,
                )

                for condition in generator.ifs:
                    self.visit(condition)

            if isinstance(node, ast.DictComp):
                self.visit(node.key)
                self.visit(node.value)

            else:
                self.visit(node.elt)

        finally:
            self.bindings = previous_bindings

            self.loop_depth = previous_loop_depth

            self.variable_loop_depth = (
                previous_variable_depth
            )

    visit_ListComp = visit_comprehension_expression
    visit_SetComp = visit_comprehension_expression
    visit_DictComp = visit_comprehension_expression

    def visit_GeneratorExp(self, node):
        # Generator execution is deferred.
        # Do not inherit the enclosing loop depth.
        previous_loop_depth = self.loop_depth

        previous_variable_depth = (
            self.variable_loop_depth
        )

        self.loop_depth = 0
        self.variable_loop_depth = 0

        try:
            self.visit_comprehension_expression(node)

        finally:
            self.loop_depth = previous_loop_depth

            self.variable_loop_depth = (
                previous_variable_depth
            )


class AlgorithmicAnalyzer:

    def analyze(
        self,
        tree: ast.AST,
    ) -> list[AlgorithmicPattern]:

        visitor = AlgorithmicAnalysisVisitor()

        visitor.shadowed_names = (
            visitor.discover_shadowed_names(tree)
        )

        visitor.visit(tree)

        if visitor.truncated:
            raise RuntimeError(
                "Algorithmic pattern limit reached"
            )

        unique_patterns = {}

        for pattern in visitor.patterns:
            key = (
                pattern.pattern_type,
                pattern.line_number,
                pattern.column,
                pattern.operation,
                pattern.symbol,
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
                pattern.symbol or "",
            ),
        )