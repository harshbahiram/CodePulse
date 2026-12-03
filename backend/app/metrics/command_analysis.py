import ast

from dataclasses import dataclass
from enum import Enum

from app.core.security_policy import (
    OS_COMMAND_FUNCTIONS,
    SUBPROCESS_COMMAND_FUNCTIONS,
    IMPLICIT_SHELL_FUNCTIONS
)

from app.metrics.assignment_tracking import (
    AssignmentTracker
)

from app.metrics.call_discovery import (
    FunctionCallDiscovery,
    CallResolution,
    get_call_argument
)


class CommandConstructionType(str, Enum):

    STATIC_STRING = "static_string"

    STATIC_ARGUMENT_LIST = "static_argument_list"

    DYNAMIC_ARGUMENT_LIST = "dynamic_argument_list"

    F_STRING = "f_string"

    CONCATENATION = "concatenation"

    FORMATTING = "formatting"

    DYNAMIC = "dynamic"


class ShellMode(str, Enum):

    ENABLED = "enabled"

    DISABLED = "disabled"

    IMPLICIT = "implicit"

    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class CommandExecution:

    node: ast.Call

    function_name: str

    construction_type: CommandConstructionType

    shell_mode: ShellMode

    @property
    def uses_shell(self) -> bool:

        return self.shell_mode in {
            ShellMode.ENABLED,
            ShellMode.IMPLICIT
        }

    @property
    def is_dynamic(self) -> bool:

        return self.construction_type not in {
            CommandConstructionType.STATIC_STRING,
            CommandConstructionType.STATIC_ARGUMENT_LIST
        }

class CommandExpressionAnalyzer:

    @staticmethod
    def classify(
        expression: ast.AST
    ) -> CommandConstructionType:

        if (
            isinstance(expression, ast.Constant)
            and isinstance(expression.value, str)
        ):

            return CommandConstructionType.STATIC_STRING

        if isinstance(expression, (ast.List, ast.Tuple)):

            if all(
                isinstance(element, ast.Constant)
                and isinstance(element.value, str)

                for element in expression.elts
            ):

                return (
                    CommandConstructionType
                    .STATIC_ARGUMENT_LIST
                )

            return (
                CommandConstructionType
                .DYNAMIC_ARGUMENT_LIST
            )

        if isinstance(expression, ast.JoinedStr):

            if any(
                isinstance(value, ast.FormattedValue)

                for value in expression.values
            ):

                return CommandConstructionType.F_STRING

            return CommandConstructionType.STATIC_STRING

        if isinstance(expression, ast.BinOp):

            if isinstance(expression.op, ast.Add):

                return CommandConstructionType.CONCATENATION

            if isinstance(expression.op, ast.Mod):

                return CommandConstructionType.FORMATTING

        if isinstance(expression, ast.Call):

            if (
                isinstance(expression.func, ast.Attribute)
                and expression.func.attr == "format"
            ):

                return CommandConstructionType.FORMATTING

        return CommandConstructionType.DYNAMIC

class ShellConfigurationAnalyzer:

    @staticmethod
    def analyze(
        function_name,
        call,
        bindings
    ) -> ShellMode:

        if function_name in IMPLICIT_SHELL_FUNCTIONS:

            return ShellMode.IMPLICIT

        shell_argument = None

        for keyword in call.keywords:

            if keyword.arg == "shell":

                shell_argument = keyword.value

                break

        # Popen's shell argument can also be positional.
        # Wrapper functions may forward positional arguments
        # to Popen.

        if shell_argument is None and len(call.args) > 8:

            if not any(
                isinstance(arg, ast.Starred)
                for arg in call.args[:9]
            ):

                shell_argument = call.args[8]

            else:

                return ShellMode.UNKNOWN

        if shell_argument is None:

            if any(
                keyword.arg is None
                for keyword in call.keywords
            ):

                return ShellMode.UNKNOWN

            if any(
                isinstance(arg, ast.Starred)
                for arg in call.args
            ):

                return ShellMode.UNKNOWN

            return ShellMode.DISABLED

        expression = AssignmentTracker.resolve(
            shell_argument,
            bindings
        )

        if isinstance(expression, ast.Constant):

            if expression.value is True:

                return ShellMode.ENABLED

            if expression.value is False:

                return ShellMode.DISABLED

        return ShellMode.UNKNOWN

class CommandExecutionAnalyzer:

    SUPPORTED_FUNCTIONS = (
        OS_COMMAND_FUNCTIONS
        | SUBPROCESS_COMMAND_FUNCTIONS
    )

    def __init__(self):

        self.tracker = AssignmentTracker()

        self.expression_analyzer = (
            CommandExpressionAnalyzer()
        )

    def analyze(
        self,
        tree: ast.Module
    ) -> list[CommandExecution]:

        if not isinstance(tree, ast.Module):

            raise TypeError(
                "Expected a Python module AST"
            )

        resolved_calls = {
            id(call.node): call

            for call in FunctionCallDiscovery().discover(
                tree
            )
        }

        executions = []

        for tracked in self.tracker.discover(tree):

            call = tracked.node

            resolved = resolved_calls.get(
                id(call)
            )

            if resolved is None:

                continue

            if resolved.resolution == CallResolution.UNRESOLVED:

                continue

            function_name = resolved.qualified_name

            if function_name not in self.SUPPORTED_FUNCTIONS:

                continue

            keyword = (
                "command"

                if function_name in OS_COMMAND_FUNCTIONS

                else "args"
            )

            if function_name in {
                "subprocess.getoutput",
                "subprocess.getstatusoutput"
            }:

                keyword = "cmd"

            argument = get_call_argument(
                call,
                position=0,
                keyword=keyword
            )

            if argument is None:

                # Starred or expanded arguments may conceal
                # the command expression.

                if (
                    any(
                        isinstance(arg, ast.Starred)
                        for arg in call.args
                    )

                    or any(
                        item.arg is None
                        for item in call.keywords
                    )
                ):

                    construction = (
                        CommandConstructionType.DYNAMIC
                    )

                else:

                    continue

            else:

                expression = self.tracker.resolve(
                    argument,
                    tracked.bindings
                )

                construction = (
                    self.expression_analyzer.classify(
                        expression
                    )
                )

            shell_mode = ShellConfigurationAnalyzer.analyze(
                function_name,
                call,
                tracked.bindings
            )

            executions.append(
                CommandExecution(
                    node=call,
                    function_name=function_name,
                    construction_type=construction,
                    shell_mode=shell_mode
                )
            )

        return executions