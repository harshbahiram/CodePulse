import ast
import re

from dataclasses import dataclass
from enum import Enum

from app.core.security_policy import (
    SQL_EXECUTION_METHODS,
    SQL_RECEIVER_NAMES,
    SQL_STATEMENT_KEYWORDS,
    MAX_SQL_EXPRESSION_NODES
)

from app.metrics.assignment_tracking import (
    AssignmentTracker
)

from app.metrics.call_discovery import (
    FunctionCallDiscovery,
    CallResolution,
    get_call_argument
)


class SQLConstructionType(str, Enum):

    STATIC = "static"

    F_STRING = "f_string"

    CONCATENATION = "concatenation"

    FORMAT = "format"

    PERCENT_FORMAT = "percent_format"

    DYNAMIC = "dynamic"


@dataclass(frozen=True, slots=True)
class SQLExecution:

    node: ast.Call

    method_name: str

    construction_type: SQLConstructionType

    contains_sql: bool

    has_parameters: bool

    recognized_receiver: bool

class SQLExpressionAnalyzer:

    SQL_PATTERN = re.compile(
        r"\b(?:"
        + "|".join(sorted(SQL_STATEMENT_KEYWORDS))
        + r")\b",
        re.IGNORECASE
    )

    @classmethod
    def contains_sql(cls, expression: ast.AST) -> bool:

        for index, node in enumerate(
            ast.walk(expression)
        ):

            if index >= MAX_SQL_EXPRESSION_NODES:
                return False

            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and cls.SQL_PATTERN.search(node.value)
            ):

                return True

        return False

    @staticmethod
    def classify(
        expression: ast.AST
    ) -> SQLConstructionType:

        if (
            isinstance(expression, ast.Constant)
            and isinstance(expression.value, str)
        ):

            return SQLConstructionType.STATIC

        if isinstance(expression, ast.JoinedStr):

            if any(
                isinstance(value, ast.FormattedValue)
                for value in expression.values
            ):

                return SQLConstructionType.F_STRING

            return SQLConstructionType.STATIC

        if isinstance(expression, ast.BinOp):

            if isinstance(expression.op, ast.Add):

                return SQLConstructionType.CONCATENATION

            if isinstance(expression.op, ast.Mod):

                return SQLConstructionType.PERCENT_FORMAT

        if isinstance(expression, ast.Call):

            if (
                isinstance(expression.func, ast.Attribute)
                and expression.func.attr == "format"
            ):

                return SQLConstructionType.FORMAT

        return SQLConstructionType.DYNAMIC

class SQLExecutionAnalyzer:

    def __init__(self):

        self.tracker = AssignmentTracker()

        self.expression_analyzer = (
            SQLExpressionAnalyzer()
        )

    @staticmethod
    def _recognized_receiver(
        function: ast.Attribute
    ) -> bool:

        receiver = function.value

        if isinstance(receiver, ast.Name):

            return receiver.id.lower() in (
                SQL_RECEIVER_NAMES
            )

        if isinstance(receiver, ast.Attribute):

            return receiver.attr.lower() in (
                SQL_RECEIVER_NAMES
            )

        if isinstance(receiver, ast.Call):

            return (
                isinstance(receiver.func, ast.Attribute)
                and receiver.func.attr == "cursor"
            )

        return False

    @staticmethod
    def _has_parameters(call: ast.Call) -> bool:

        if len(call.args) > 1:

            return True

        return any(
            keyword.arg in {
                "parameters",
                "params"
            }

            for keyword in call.keywords
        )

    def analyze(
        self,
        tree: ast.Module
    ) -> list[SQLExecution]:

        resolved_calls = {
            id(call.node): call

            for call in FunctionCallDiscovery().discover(
                tree
            )
        }

        executions = []

        for tracked in self.tracker.discover(tree):

            call = tracked.node

            if not isinstance(call.func, ast.Attribute):
                continue

            method = call.func.attr

            if method not in SQL_EXECUTION_METHODS:
                continue

            argument = get_call_argument(
                call,
                position=0,
                keyword="query"
            )

            if argument is None:

                argument = get_call_argument(
                    call,
                    position=0,
                    keyword="statement"
                )

            if argument is None:
                continue

            expression = self.tracker.resolve(
                argument,
                tracked.bindings
            )

            # Recognize imported SQLAlchemy text wrappers.

            if isinstance(expression, ast.Call):

                resolved = resolved_calls.get(
                    id(expression)
                )

                if (
                    resolved is not None
                    and resolved.resolution
                    == CallResolution.IMPORT
                    and resolved.qualified_name
                    == "sqlalchemy.text"
                ):

                    inner = get_call_argument(
                        expression,
                        position=0,
                        keyword="text"
                    )

                    if inner is not None:

                        expression = inner

            construction = (
                self.expression_analyzer.classify(
                    expression
                )
            )

            contains_sql = (
                self.expression_analyzer.contains_sql(
                    expression
                )
            )

            recognized_receiver = (
                self._recognized_receiver(call.func)
            )

            if not contains_sql and not recognized_receiver:
                continue

            executions.append(
                SQLExecution(
                    node=call,
                    method_name=method,
                    construction_type=construction,
                    contains_sql=contains_sql,
                    has_parameters=self._has_parameters(
                        call
                    ),
                    recognized_receiver=recognized_receiver
                )
            )

        return executions