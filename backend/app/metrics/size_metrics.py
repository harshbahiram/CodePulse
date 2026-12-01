import ast

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FunctionSizeMetrics:

    total_lines: int

    total_parameters: int

    positional_only_parameters: int

    positional_parameters: int

    keyword_only_parameters: int

    has_varargs: bool

    has_kwargs: bool

    receiver_excluded: bool


@dataclass(frozen=True, slots=True)
class ClassSizeMetrics:

    total_lines: int

    total_methods: int

    async_methods: int

class DirectMethodDiscovery(ast.NodeVisitor):

    def __init__(self):

        self.methods = []

    def visit_FunctionDef(self, node):

        self.methods.append(node)

    def visit_AsyncFunctionDef(self, node):

        self.methods.append(node)

    def visit_ClassDef(self, node):

        return

    def discover(self, node: ast.ClassDef):

        self.methods = []

        for statement in node.body:

            self.visit(statement)

        return list(self.methods)

class FunctionSizeCalculator:

    @staticmethod
    def _decorator_name(node):

        if isinstance(node, ast.Name):

            return node.id

        if isinstance(node, ast.Attribute):

            return node.attr

        return None

    def _is_static_method(self, node):

        return any(
            self._decorator_name(decorator)
            == "staticmethod"
            for decorator in node.decorator_list
        )

    def calculate(
        self,
        node: ast.FunctionDef | ast.AsyncFunctionDef,
        *,
        is_method: bool = False
    ) -> FunctionSizeMetrics:

        if not isinstance(
            node,
            (ast.FunctionDef, ast.AsyncFunctionDef)
        ):

            raise TypeError(
                "Expected a Python function node"
            )

        total_lines = (
            (node.end_lineno or node.lineno)
            - node.lineno
            + 1
        )

        arguments = node.args

        positional_only = len(
            arguments.posonlyargs
        )

        positional = len(
            arguments.args
        )

        keyword_only = len(
            arguments.kwonlyargs
        )

        has_varargs = (
            arguments.vararg is not None
        )

        has_kwargs = (
            arguments.kwarg is not None
        )

        receiver_excluded = False

        positional_arguments = [
            *arguments.posonlyargs,
            *arguments.args
        ]

        if (
            is_method
            and not self._is_static_method(node)
            and positional_arguments
            and positional_arguments[0].arg
            in {"self", "cls"}
        ):

            receiver_excluded = True

            if positional_only:

                positional_only -= 1

            else:

                positional -= 1

        total_parameters = (
            positional_only
            + positional
            + keyword_only
            + int(has_varargs)
            + int(has_kwargs)
        )

        return FunctionSizeMetrics(
            total_lines=total_lines,

            total_parameters=total_parameters,

            positional_only_parameters=(
                positional_only
            ),

            positional_parameters=positional,

            keyword_only_parameters=keyword_only,

            has_varargs=has_varargs,

            has_kwargs=has_kwargs,

            receiver_excluded=receiver_excluded
        )

class ClassSizeCalculator:

    def calculate(
        self,
        node: ast.ClassDef
    ) -> ClassSizeMetrics:

        if not isinstance(node, ast.ClassDef):

            raise TypeError(
                "Expected a Python class node"
            )

        total_lines = (
            (node.end_lineno or node.lineno)
            - node.lineno
            + 1
        )

        methods = DirectMethodDiscovery().discover(
            node
        )

        async_methods = sum(
            isinstance(method, ast.AsyncFunctionDef)
            for method in methods
        )

        return ClassSizeMetrics(
            total_lines=total_lines,

            total_methods=len(methods),

            async_methods=async_methods
        )

def discover_method_nodes(
    tree: ast.Module
) -> set[ast.AST]:

    methods = set()

    for node in ast.walk(tree):

        if isinstance(node, ast.ClassDef):

            discovered = (
                DirectMethodDiscovery().discover(node)
            )

            methods.update(discovered)

    return methods

