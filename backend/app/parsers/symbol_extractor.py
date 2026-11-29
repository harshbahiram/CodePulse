import ast

from app.core.symbol_policy import (
    MAX_SYMBOLS_PER_FILE,
    MAX_EXPRESSION_LENGTH,
    MAX_SCOPE_DEPTH
)

from app.parsers.python_parser import (
    ParsedPythonFile
)

from app.schemas.python_symbols import (
    ParameterKind,
    FunctionKind,
    ParameterSymbol,
    FunctionSymbol,
    ClassSymbol,
    ImportSymbol,
    PythonFileSymbols
)


class PythonSymbolExtractor(ast.NodeVisitor):

    def __init__(self):

        self._reset()

    def _reset(self):

        self.functions = []

        self.classes = []

        self.imports = []

        self.scopes = []

        self.truncated = False

    def _has_capacity(self) -> bool:

        total = (
            len(self.functions)
            + len(self.classes)
            + len(self.imports)
        )

        if total >= MAX_SYMBOLS_PER_FILE:

            self.truncated = True

            return False

        return True

    def _parent_scope(self) -> str | None:

        if not self.scopes:

            return None

        return ".".join(
            name for name, _ in self.scopes
        )

    def _qualified_name(
        self,
        name: str
    ) -> str:

        parent = self._parent_scope()

        return (
            f"{parent}.{name}"
            if parent
            else name
        )

    def _expression(
        self,
        node
    ) -> str | None:

        if node is None:

            return None

        if isinstance(node, ast.Name):

            result = node.id

        elif isinstance(node, ast.Attribute):

            parent = self._expression(
                node.value
            )

            result = f"{parent}.{node.attr}"

        elif isinstance(node, ast.Subscript):

            value = self._expression(node.value)

            index = self._expression(node.slice)

            result = f"{value}[{index}]"

        elif isinstance(node, ast.Tuple):

            result = ", ".join(
                self._expression(item)
                for item in node.elts
            )

        elif isinstance(node, ast.BinOp) and isinstance(
            node.op,
            ast.BitOr
        ):

            left = self._expression(node.left)

            right = self._expression(node.right)

            result = f"{left} | {right}"

        elif isinstance(node, ast.Call):

            function = self._expression(
                node.func
            )

            result = f"{function}(...)"

        elif isinstance(node, ast.Constant):

            if node.value is None:

                result = "None"

            elif node.value is Ellipsis:

                result = "..."

            else:

                result = "<literal>"

        else:

            result = f"<{type(node).__name__}>"

        return result[:MAX_EXPRESSION_LENGTH]

    def _extract_decorators(
        self,
        node
    ) -> list[str]:

        return [
            self._expression(decorator)
            for decorator in node.decorator_list
        ]

    def _extract_parameters(
        self,
        arguments: ast.arguments
    ) -> list[ParameterSymbol]:

        parameters = []

        positional = (
            arguments.posonlyargs
            + arguments.args
        )

        default_start = (
            len(positional)
            - len(arguments.defaults)
        )

        for index, argument in enumerate(
            positional
        ):

            kind = (
                ParameterKind.POSITIONAL_ONLY
                if index < len(arguments.posonlyargs)
                else ParameterKind.POSITIONAL_OR_KEYWORD
            )

            parameters.append(
                ParameterSymbol(
                    name=argument.arg,

                    annotation=self._expression(
                        argument.annotation
                    ),

                    kind=kind,

                    has_default=(
                        index >= default_start
                    )
                )
            )

        if arguments.vararg:

            parameters.append(
                ParameterSymbol(
                    name=arguments.vararg.arg,

                    annotation=self._expression(
                        arguments.vararg.annotation
                    ),

                    kind=ParameterKind.VAR_POSITIONAL
                )
            )

        for argument, default in zip(
            arguments.kwonlyargs,
            arguments.kw_defaults
        ):

            parameters.append(
                ParameterSymbol(
                    name=argument.arg,

                    annotation=self._expression(
                        argument.annotation
                    ),

                    kind=ParameterKind.KEYWORD_ONLY,

                    has_default=default is not None
                )
            )

        if arguments.kwarg:

            parameters.append(
                ParameterSymbol(
                    name=arguments.kwarg.arg,

                    annotation=self._expression(
                        arguments.kwarg.annotation
                    ),

                    kind=ParameterKind.VAR_KEYWORD
                )
            )

        return parameters

    def _function_kind(self) -> FunctionKind:

        if not self.scopes:

            return FunctionKind.FUNCTION

        _, parent_kind = self.scopes[-1]

        if parent_kind == "class":

            return FunctionKind.METHOD

        return FunctionKind.NESTED_FUNCTION

    def _visit_scope_body(
        self,
        node,
        scope_kind
    ):

        if len(self.scopes) >= MAX_SCOPE_DEPTH:

            self.truncated = True

            return

        self.scopes.append(
            (node.name, scope_kind)
        )

        try:

            for statement in node.body:

                self.visit(statement)

        finally:

            self.scopes.pop()

    def _extract_function(
        self,
        node,
        is_async=False
    ):

        if not self._has_capacity():

            return

        end_line = (
            node.end_lineno
            or node.lineno
        )

        symbol = FunctionSymbol(
            name=node.name,

            qualified_name=self._qualified_name(
                node.name
            ),

            parent_scope=self._parent_scope(),

            kind=self._function_kind(),

            is_async=is_async,

            parameters=self._extract_parameters(
                node.args
            ),

            return_annotation=self._expression(
                node.returns
            ),

            decorators=self._extract_decorators(
                node
            ),

            has_docstring=(
                ast.get_docstring(node) is not None
            ),

            line_number=node.lineno,

            end_line_number=end_line,

            total_lines=(
                end_line - node.lineno + 1
            )
        )

        self.functions.append(symbol)

        self._visit_scope_body(
            node,
            "function"
        )

    def visit_FunctionDef(
        self,
        node: ast.FunctionDef
    ):

        self._extract_function(
            node,
            is_async=False
        )

    def visit_AsyncFunctionDef(
        self,
        node: ast.AsyncFunctionDef
    ):

        self._extract_function(
            node,
            is_async=True
        )

    def visit_ClassDef(
        self,
        node: ast.ClassDef
    ):

        if not self._has_capacity():

            return

        end_line = (
            node.end_lineno
            or node.lineno
        )

        symbol = ClassSymbol(
            name=node.name,

            qualified_name=self._qualified_name(
                node.name
            ),

            parent_scope=self._parent_scope(),

            bases=[
                self._expression(base)
                for base in node.bases
            ],

            decorators=self._extract_decorators(
                node
            ),

            has_docstring=(
                ast.get_docstring(node) is not None
            ),

            line_number=node.lineno,

            end_line_number=end_line,

            total_lines=(
                end_line - node.lineno + 1
            )
        )

        self.classes.append(symbol)

        self._visit_scope_body(
            node,
            "class"
        )

    def visit_Import(
        self,
        node: ast.Import
    ):

        for item in node.names:

            if not self._has_capacity():

                return

            self.imports.append(
                ImportSymbol(
                    module=item.name,

                    alias=item.asname,

                    relative_level=0,

                    is_from_import=False,

                    parent_scope=self._parent_scope(),

                    line_number=node.lineno
                )
            )

    def visit_ImportFrom(
        self,
        node: ast.ImportFrom
    ):

        for item in node.names:

            if not self._has_capacity():

                return

            self.imports.append(
                ImportSymbol(
                    module=node.module,

                    imported_name=item.name,

                    alias=item.asname,

                    relative_level=node.level,

                    is_from_import=True,

                    is_star_import=(
                        item.name == "*"
                    ),

                    parent_scope=self._parent_scope(),

                    line_number=node.lineno
                )
            )

    def extract(
        self,
        parsed: ParsedPythonFile
    ) -> PythonFileSymbols:

        self._reset()

        self.visit(parsed.tree)

        return PythonFileSymbols(
            path=parsed.path,

            functions=sorted(
                self.functions,
                key=lambda item: (
                    item.line_number,
                    item.qualified_name
                )
            ),

            classes=sorted(
                self.classes,
                key=lambda item: (
                    item.line_number,
                    item.qualified_name
                )
            ),

            imports=sorted(
                self.imports,
                key=lambda item: item.line_number
            ),

            has_module_docstring=(
                ast.get_docstring(parsed.tree)
                is not None
            ),

            truncated=self.truncated
        )
