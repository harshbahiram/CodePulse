import ast
from dataclasses import dataclass, field


@dataclass(slots=True)
class ImportBinding:

    imported_name: str

    binding_name: str

    line_number: int

    column: int

    end_line: int

    end_column: int

    used: bool = False

    exempt: bool = False


@dataclass(slots=True)
class Scope:

    kind: str

    parent: "Scope | None" = None

    imports: list[ImportBinding] = field(
        default_factory=list
    )

    local_names: set[str] = field(
        default_factory=set
    )

    loaded_names: set[str] = field(
        default_factory=set
    )

    global_names: set[str] = field(
        default_factory=set
    )

    nonlocal_names: set[str] = field(
        default_factory=set
    )


@dataclass(frozen=True, slots=True)
class ImportUsageResult:

    total_imports: int

    used_imports: int

    exempt_imports: int

    unused_imports: tuple[ImportBinding, ...]

class ImportUsageAnalyzer(ast.NodeVisitor):

    def __init__(self):

        self._reset()

    def _reset(self):

        self.root = Scope(kind="module")

        self.current = self.root

        self.scopes = [self.root]

        self.dynamic_usage = False

        self.exported_names = set()

    def _enter_scope(self, kind):

        scope = Scope(
            kind=kind,
            parent=self.current
        )

        self.scopes.append(scope)

        self.current = scope

    def _leave_scope(self):

        self.current = self.current.parent

    def _visit_statements(self, statements):

        for statement in statements:

            self.visit(statement)

    def visit_Name(self, node):

        if isinstance(node.ctx, ast.Load):

            self.current.loaded_names.add(
                node.id
            )

        elif isinstance(
            node.ctx,
            (ast.Store, ast.Del)
        ):

            self.current.local_names.add(
                node.id
            )

    def visit_Global(self, node):

        self.current.global_names.update(
            node.names
        )

    def visit_Nonlocal(self, node):

        self.current.nonlocal_names.update(
            node.names
        )

    def _add_import(
        self,
        node,
        alias,
        imported_name,
        binding_name,
        exempt=False
    ):

        binding = ImportBinding(
            imported_name=imported_name,

            binding_name=binding_name,

            line_number=alias.lineno,

            column=alias.col_offset,

            end_line=(
                alias.end_lineno
                or alias.lineno
            ),

            end_column=(
                alias.end_col_offset
                or alias.col_offset
            ),

            exempt=exempt
        )

        self.current.imports.append(binding)

        self.current.local_names.add(
            binding_name
        )

    def visit_Import(self, node):

        for alias in node.names:

            binding_name = (
                alias.asname
                or alias.name.split(".")[0]
            )

            self._add_import(
                node,
                alias,
                alias.name,
                binding_name,

                exempt=(
                    alias.asname == alias.name
                )
            )

    def visit_ImportFrom(self, node):

        module = (
            "." * node.level
            + (node.module or "")
        )

        for alias in node.names:

            if alias.name == "*":

                self.dynamic_usage = True

                continue

            imported_name = (
                f"{module}.{alias.name}"
                if node.module
                else f"{module}{alias.name}"
            )

            self._add_import(
                node,

                alias,

                imported_name,

                alias.asname or alias.name,

                exempt=(
                    node.module == "__future__"
                    or alias.asname == alias.name
                )
            )

    def _visit_annotation(self, annotation):

        if annotation is None:

            return

        if (
            isinstance(annotation, ast.Constant)
            and isinstance(annotation.value, str)
        ):

            try:

                expression = ast.parse(
                    annotation.value,
                    mode="eval"
                )

            except (
                SyntaxError,
                ValueError,
                RecursionError
            ):

                self.dynamic_usage = True

                return

            for node in ast.walk(expression):

                if isinstance(node, ast.Name):

                    self.current.loaded_names.add(
                        node.id
                    )

        else:

            self.visit(annotation)

    def _visit_function(self, node):

        self.current.local_names.add(
            node.name
        )

        for decorator in node.decorator_list:

            self.visit(decorator)

        arguments = [
            *node.args.posonlyargs,
            *node.args.args,
            *node.args.kwonlyargs
        ]

        if node.args.vararg:

            arguments.append(
                node.args.vararg
            )

        if node.args.kwarg:

            arguments.append(
                node.args.kwarg
            )

        for argument in arguments:

            self._visit_annotation(
                argument.annotation
            )

        self._visit_annotation(
            node.returns
        )

        for default in [
            *node.args.defaults,
            *node.args.kw_defaults
        ]:

            if default is not None:

                self.visit(default)

        if getattr(node, "type_params", []):

            self.dynamic_usage = True

        self._enter_scope("function")

        try:

            self.current.local_names.update(
                argument.arg
                for argument in arguments
            )

            self._visit_statements(
                node.body
            )

        finally:

            self._leave_scope()

    def visit_FunctionDef(self, node):

        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node):

        self._visit_function(node)

    def visit_ClassDef(self, node):

        self.current.local_names.add(
            node.name
        )

        for expression in [
            *node.decorator_list,
            *node.bases,
            *node.keywords
        ]:

            self.visit(expression)

        if getattr(node, "type_params", []):

            self.dynamic_usage = True

        self._enter_scope("class")

        try:

            self._visit_statements(
                node.body
            )

        finally:

            self._leave_scope()

    def visit_AnnAssign(self, node):

        self.visit(node.target)

        self._visit_annotation(
            node.annotation
        )

        if node.value is not None:

            self.visit(node.value)

    def visit_Call(self, node):

        if (
            isinstance(node.func, ast.Name)
            and node.func.id in {
                "eval",
                "exec",
                "globals",
                "locals",
                "vars",
                "get_type_hints"
            }
        ):

            self.dynamic_usage = True

        self.generic_visit(node)

    def visit_Lambda(self, node):

        # Conservative handling of lambda scopes.
        self.dynamic_usage = True

        self.generic_visit(node)

    def visit_ListComp(self, node):

        self.dynamic_usage = True

        self.generic_visit(node)

    def visit_SetComp(self, node):

        self.dynamic_usage = True

        self.generic_visit(node)

    def visit_DictComp(self, node):

        self.dynamic_usage = True

        self.generic_visit(node)

    def visit_GeneratorExp(self, node):

        self.dynamic_usage = True

        self.generic_visit(node)

    def visit_ExceptHandler(self, node):

        if node.name:

            self.current.local_names.add(
                node.name
            )

        self.generic_visit(node)

    def visit_MatchAs(self, node):

        if node.name:

            self.current.local_names.add(
                node.name
            )

        self.generic_visit(node)

    def visit_MatchStar(self, node):

        if node.name:

            self.current.local_names.add(
                node.name
            )

    def visit_MatchMapping(self, node):

        if node.rest:

            self.current.local_names.add(
                node.rest
            )

        self.generic_visit(node)

    def _collect_exports(self, tree):

        for node in ast.walk(tree):

            if (
                isinstance(node, ast.Name)
                and node.id == "__all__"
            ):

                self.dynamic_usage = True

        for statement in tree.body:

            if not isinstance(
                statement,
                ast.Assign
            ):

                continue

            is_export = any(
                isinstance(target, ast.Name)
                and target.id == "__all__"
                for target in statement.targets
            )

            if not is_export:

                continue

            if isinstance(
                statement.value,
                (ast.List, ast.Tuple, ast.Set)
            ):

                for item in statement.value.elts:

                    if (
                        isinstance(item, ast.Constant)
                        and isinstance(item.value, str)
                    ):

                        self.exported_names.add(
                            item.value
                        )

    def _mark_usage(self, scope, name):

        current = scope

        while current is not None:

            if name in current.global_names:

                current = self.root

            elif name in current.nonlocal_names:

                current = current.parent

                continue

            matches = [
                binding
                for binding in current.imports
                if binding.binding_name == name
            ]

            if matches:

                for binding in matches:

                    binding.used = True

                return

            if name in current.local_names:

                # Class bodies have dynamic lookup
                # behavior, so continue conservatively.
                if current.kind != "class":

                    return

            parent = current.parent

            if current.kind in {
                "function",
                "class"
            }:

                while (
                    parent is not None
                    and parent.kind == "class"
                ):

                    parent = parent.parent

            current = parent

    def analyze(
        self,
        tree: ast.Module,
        *,
        file_path: str = ""
    ) -> ImportUsageResult:

        self._reset()

        self._collect_exports(tree)

        self.visit(tree)

        for scope in self.scopes:

            if (
                scope.global_names
                or scope.nonlocal_names
            ):

                self.dynamic_usage = True

            for name in scope.loaded_names:

                self._mark_usage(
                    scope,
                    name
                )

        bindings = [
            binding
            for scope in self.scopes
            for binding in scope.imports
        ]

        is_package_initializer = (
            file_path.endswith("__init__.py")
            or file_path.endswith("__init__.pyi")
        )

        is_stub = file_path.endswith(".pyi")

        for binding in bindings:

            if (
                self.dynamic_usage
                or is_package_initializer
                or is_stub
                or binding.binding_name
                in self.exported_names
            ):

                binding.exempt = True

        unused = tuple(
            sorted(
                (
                    binding
                    for binding in bindings
                    if not binding.used
                    and not binding.exempt
                ),
                key=lambda binding: (
                    binding.line_number,
                    binding.column
                )
            )
        )

        return ImportUsageResult(
            total_imports=len(bindings),

            used_imports=sum(
                binding.used
                and not binding.exempt
                for binding in bindings
            ),

            exempt_imports=sum(
                binding.exempt
                for binding in bindings
            ),

            unused_imports=unused
        )