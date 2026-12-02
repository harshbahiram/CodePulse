import ast

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MutableDefault:

    parameter_name: str

    default_type: str

    start_line: int

    end_line: int

    start_column: int

    end_column: int

    is_constructor: bool

class MutableDefaultAnalyzer:

    MUTABLE_EXPRESSIONS = {
        ast.List: "list",
        ast.Dict: "dict",
        ast.Set: "set",
        ast.ListComp: "list comprehension",
        ast.DictComp: "dict comprehension",
        ast.SetComp: "set comprehension"
    }

    MUTABLE_CONSTRUCTORS = {
        "list",
        "dict",
        "set",
        "bytearray"
    }

    def _classify(self, node):

        expression_type = (
            self.MUTABLE_EXPRESSIONS.get(
                type(node)
            )
        )

        if expression_type:

            return expression_type, False

        if isinstance(node, ast.Call):

            if (
                isinstance(node.func, ast.Name)

                and node.func.id
                in self.MUTABLE_CONSTRUCTORS
            ):

                return node.func.id, True

        return None

    def _parameter_defaults(self, arguments):

        positional = [
            *arguments.posonlyargs,
            *arguments.args
        ]

        offset = (
            len(positional)
            - len(arguments.defaults)
        )

        for parameter, default in zip(
            positional[offset:],
            arguments.defaults
        ):

            yield parameter, default

        for parameter, default in zip(
            arguments.kwonlyargs,
            arguments.kw_defaults
        ):

            if default is not None:

                yield parameter, default

    def analyze(
        self,
        node: ast.FunctionDef | ast.AsyncFunctionDef
    ) -> list[MutableDefault]:

        if not isinstance(
            node,
            (ast.FunctionDef, ast.AsyncFunctionDef)
        ):

            raise TypeError(
                "Expected a Python function node"
            )

        results = []

        for parameter, default in (
            self._parameter_defaults(node.args)
        ):

            classification = self._classify(
                default
            )

            if classification is None:

                continue

            default_type, is_constructor = (
                classification
            )

            results.append(
                MutableDefault(
                    parameter_name=parameter.arg,

                    default_type=default_type,

                    start_line=default.lineno,

                    end_line=(
                        default.end_lineno
                        or default.lineno
                    ),

                    start_column=default.col_offset,

                    end_column=(
                        default.end_col_offset
                        or default.col_offset
                    ),

                    is_constructor=is_constructor
                )
            )

        return results

