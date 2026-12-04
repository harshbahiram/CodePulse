import ast

from dataclasses import dataclass
from itertools import combinations

from app.core.architecture_policy import (
    MAX_COHESION_FUNCTIONS,
)

from app.schemas.architecture import (
    ModuleCohesionMetrics,
)


@dataclass(frozen=True, slots=True)
class FunctionProfile:
    name: str
    line_number: int
    shared_variables: frozenset[str]
    called_functions: frozenset[str]


class FunctionBodyVisitor(ast.NodeVisitor):

    def __init__(self):
        self.loaded_names = set()
        self.local_names = set()
        self.global_names = set()
        self.called_functions = set()

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Load):
            self.loaded_names.add(node.id)

        elif isinstance(node.ctx, (ast.Store, ast.Del)):
            self.local_names.add(node.id)

    def visit_Global(self, node):
        self.global_names.update(node.names)

    def visit_Call(self, node):
        if isinstance(node.func, ast.Name):
            self.called_functions.add(node.func.id)

        self.generic_visit(node)

    def visit_Import(self, node):
        for alias in node.names:
            self.local_names.add(
                alias.asname or alias.name.split(".")[0]
            )

    def visit_ImportFrom(self, node):
        for alias in node.names:
            self.local_names.add(
                alias.asname or alias.name
            )

    def visit_ExceptHandler(self, node):
        if node.name:
            self.local_names.add(node.name)

        self.generic_visit(node)

    def visit_FunctionDef(self, node):
        self.local_names.add(node.name)

    def visit_AsyncFunctionDef(self, node):
        self.local_names.add(node.name)

    def visit_ClassDef(self, node):
        self.local_names.add(node.name)

    def visit_Lambda(self, node):
        return

    def visit_ListComp(self, node):
        return

    def visit_SetComp(self, node):
        return

    def visit_DictComp(self, node):
        return

    def visit_GeneratorExp(self, node):
        return


class ModuleCohesionAnalyzer:

    @staticmethod
    def get_module_functions(
        tree: ast.Module,
    ) -> list[ast.FunctionDef | ast.AsyncFunctionDef]:
        return [
            node
            for node in tree.body
            if isinstance(
                node,
                (ast.FunctionDef, ast.AsyncFunctionDef),
            )
        ]

    @staticmethod
    def get_module_variables(
        tree: ast.Module,
    ) -> set[str]:

        variables = set()

        for node in tree.body:
            targets = []

            if isinstance(node, ast.Assign):
                targets = node.targets

            elif isinstance(node, ast.AnnAssign):
                targets = [node.target]

            for target in targets:
                for child in ast.walk(target):
                    if (
                        isinstance(child, ast.Name)
                        and isinstance(child.ctx, ast.Store)
                    ):
                        variables.add(child.id)

        return variables

    @staticmethod
    def get_parameter_names(function) -> set[str]:
        arguments = function.args

        parameters = {
            argument.arg
            for argument in (
                arguments.posonlyargs
                + arguments.args
                + arguments.kwonlyargs
            )
        }

        if arguments.vararg:
            parameters.add(arguments.vararg.arg)

        if arguments.kwarg:
            parameters.add(arguments.kwarg.arg)

        return parameters

    def build_profile(
        self,
        function,
        module_variables: set[str],
        module_functions: set[str],
    ) -> FunctionProfile:

        visitor = FunctionBodyVisitor()

        for statement in function.body:
            visitor.visit(statement)

        local_names = (
            visitor.local_names
            | self.get_parameter_names(function)
        ) - visitor.global_names

        shared_variables = (
            (
                visitor.loaded_names
                | (
                    visitor.local_names
                    & visitor.global_names
                )
            )
            & module_variables
        ) - local_names

        called_functions = (
            visitor.called_functions
            & module_functions
        ) - local_names

        called_functions.discard(function.name)

        return FunctionProfile(
            name=function.name,
            line_number=function.lineno,
            shared_variables=frozenset(shared_variables),
            called_functions=frozenset(called_functions),
        )

    @staticmethod
    def are_related(
        first: FunctionProfile,
        second: FunctionProfile,
    ) -> bool:

        if first.shared_variables & second.shared_variables:
            return True

        if second.name in first.called_functions:
            return True

        if first.name in second.called_functions:
            return True

        if first.called_functions & second.called_functions:
            return True

        return False

    def analyze(
        self,
        tree: ast.Module,
    ) -> ModuleCohesionMetrics:

        if not isinstance(tree, ast.Module):
            raise TypeError("Expected Python AST module")

        functions = self.get_module_functions(tree)

        total_functions = len(functions)

        selected_functions = functions[
            :MAX_COHESION_FUNCTIONS
        ]

        module_variables = self.get_module_variables(tree)

        module_functions = {
            function.name
            for function in functions
        }

        profiles = [
            self.build_profile(
                function,
                module_variables,
                module_functions,
            )
            for function in selected_functions
        ]

        total_pairs = (
            len(profiles)
            * (len(profiles) - 1)
            // 2
        )

        related_pairs = sum(
            self.are_related(first, second)
            for first, second in combinations(profiles, 2)
        )

        cohesion = (
            round(related_pairs / total_pairs, 4)
            if total_pairs
            else None
        )

        return ModuleCohesionMetrics(
            function_count=total_functions,
            analyzed_functions=len(profiles),
            total_function_pairs=total_pairs,
            related_function_pairs=related_pairs,
            cohesion=cohesion,
            analysis_limit_reached=(
                total_functions > MAX_COHESION_FUNCTIONS
            ),
        )