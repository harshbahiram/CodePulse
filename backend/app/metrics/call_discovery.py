import ast

from dataclasses import dataclass
from enum import Enum


class CallResolution(str, Enum):

    BUILTIN = "builtin"

    IMPORT = "import"

    UNRESOLVED = "unresolved"


class ArgumentKind(str, Enum):

    LITERAL = "literal"

    DYNAMIC = "dynamic"

    MISSING = "missing"


@dataclass(frozen=True, slots=True)
class FunctionCall:

    original_name: str

    qualified_name: str

    resolution: CallResolution

    node: ast.Call

class ImportBindingDiscovery(ast.NodeVisitor):

    def __init__(self):

        self.aliases: dict[str, str] = {}

        self.shadowed_names: set[str] = set()

        self.ambiguous_names: set[str] = set()

        self.has_wildcard_import = False

    def _register_alias(
        self,
        name: str,
        qualified_name: str
    ):

        existing = self.aliases.get(name)

        if existing is not None and existing != qualified_name:

            self.ambiguous_names.add(name)

        self.aliases[name] = qualified_name

    def visit_Import(self, node: ast.Import):

        for alias in node.names:

            name = alias.asname or alias.name.split(".")[0]

            qualified_name = (
                alias.name
                if alias.asname
                else alias.name.split(".")[0]
            )

            self._register_alias(
                name,
                qualified_name
            )

    def visit_ImportFrom(self, node: ast.ImportFrom):

        for alias in node.names:

            if alias.name == "*":

                self.has_wildcard_import = True

                continue

            name = alias.asname or alias.name

            if node.level or not node.module:

                self.shadowed_names.add(name)

                continue

            self._register_alias(
                name,
                f"{node.module}.{alias.name}"
            )

    def visit_Name(self, node: ast.Name):

        if isinstance(node.ctx, (ast.Store, ast.Del)):

            self.shadowed_names.add(node.id)

    def visit_arg(self, node: ast.arg):

        self.shadowed_names.add(node.arg)

        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef):

        self.shadowed_names.add(node.name)

        self.generic_visit(node)

    def visit_AsyncFunctionDef(
        self,
        node: ast.AsyncFunctionDef
    ):

        self.shadowed_names.add(node.name)

        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef):

        self.shadowed_names.add(node.name)

        self.generic_visit(node)

    def visit_ExceptHandler(
        self,
        node: ast.ExceptHandler
    ):

        if node.name:

            self.shadowed_names.add(node.name)

        self.generic_visit(node)

    def visit_MatchAs(self, node: ast.MatchAs):

        if node.name:

            self.shadowed_names.add(node.name)

        self.generic_visit(node)

    def visit_MatchStar(self, node: ast.MatchStar):

        if node.name:

            self.shadowed_names.add(node.name)

    def visit_MatchMapping(
        self,
        node: ast.MatchMapping
    ):

        if node.rest:

            self.shadowed_names.add(node.rest)

        self.generic_visit(node)

    def discover(self, tree: ast.Module):

        self.aliases.clear()

        self.shadowed_names.clear()

        self.ambiguous_names.clear()

        self.has_wildcard_import = False

        self.visit(tree)

        return {
            name: qualified_name

            for name, qualified_name in self.aliases.items()

            if name not in self.shadowed_names

            and name not in self.ambiguous_names
        }

class FunctionCallDiscovery:

    BUILTIN_NAMES = frozenset({
        "eval",
        "exec",
        "compile",
        "__import__",
        "open",
        "input",
        "getattr",
        "setattr"
    })

    @staticmethod
    def get_expression_name(
        node: ast.AST
    ) -> str | None:

        if isinstance(node, ast.Name):

            return node.id

        if isinstance(node, ast.Attribute):

            parent = (
                FunctionCallDiscovery
                .get_expression_name(node.value)
            )

            if parent is None:

                return None

            return f"{parent}.{node.attr}"

        return None

    def discover(
        self,
        tree: ast.Module
    ) -> list[FunctionCall]:

        if not isinstance(tree, ast.Module):

            raise TypeError(
                "Expected a Python module AST"
            )

        bindings = ImportBindingDiscovery()

        aliases = bindings.discover(tree)

        blocked_names = (
            bindings.shadowed_names
            | bindings.ambiguous_names
        )

        calls = []

        for node in ast.walk(tree):

            if not isinstance(node, ast.Call):

                continue

            original_name = self.get_expression_name(
                node.func
            )

            if original_name is None:

                continue

            root, separator, remainder = (
                original_name.partition(".")
            )

            qualified_name = original_name

            resolution = CallResolution.UNRESOLVED

            if (
                root in aliases
                and not bindings.has_wildcard_import
            ):

                qualified_name = aliases[root]

                if separator:

                    qualified_name += f".{remainder}"

                resolution = CallResolution.IMPORT

            elif (
                not separator

                and root in self.BUILTIN_NAMES

                and root not in blocked_names

                and not bindings.has_wildcard_import
            ):

                qualified_name = f"builtins.{root}"

                resolution = CallResolution.BUILTIN

            calls.append(
                FunctionCall(
                    original_name=original_name,

                    qualified_name=qualified_name,

                    resolution=resolution,

                    node=node
                )
            )

        return sorted(
            calls,

            key=lambda call: (
                call.node.lineno,

                call.node.col_offset,

                call.qualified_name
            )
        )

def get_call_argument(
    call: ast.Call,
    position: int = 0,
    keyword: str | None = None
) -> ast.AST | None:

    if position < len(call.args):

        argument = call.args[position]

        if not isinstance(argument, ast.Starred):

            return argument

        return None

    if keyword is not None:

        for item in call.keywords:

            if item.arg == keyword:

                return item.value

    return None


def classify_argument(
    argument: ast.AST | None
) -> ArgumentKind:

    if argument is None:

        return ArgumentKind.MISSING

    if isinstance(argument, ast.Constant):

        return ArgumentKind.LITERAL

    return ArgumentKind.DYNAMIC