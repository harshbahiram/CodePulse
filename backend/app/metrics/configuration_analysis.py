import ast

from dataclasses import dataclass
from enum import Enum

from app.core.security_policy import (
    UNSAFE_PICKLE_FUNCTIONS,
    UNSAFE_YAML_FUNCTIONS,
    CONFIGURABLE_YAML_FUNCTIONS,
    UNSAFE_YAML_LOADERS,
    HTTP_VERIFICATION_FUNCTIONS,
    UNVERIFIED_SSL_FUNCTIONS,
    DEBUG_CONFIGURATION_FUNCTIONS,
    XML_PARSER_FUNCTIONS,
    INSECURE_TEMP_FILE_FUNCTIONS
)

from app.metrics.call_discovery import (
    FunctionCallDiscovery,
    CallResolution,
    get_call_argument
)

from app.metrics.assignment_tracking import (
    AssignmentTracker
)


class ConfigurationIssueType(str, Enum):

    UNSAFE_PICKLE = "unsafe_pickle"

    UNSAFE_YAML = "unsafe_yaml"

    DISABLED_SSL = "disabled_ssl"

    DEBUG_ENABLED = "debug_enabled"

    UNSAFE_XML = "unsafe_xml"

    INSECURE_TEMP_FILE = "insecure_temp_file"


@dataclass(frozen=True, slots=True)
class ConfigurationIssue:

    node: ast.Call

    issue_type: ConfigurationIssueType

    function_name: str

    detail: str

class ConfigurationValueResolver:

    @staticmethod
    def get_keyword(call, name, bindings):

        for keyword in call.keywords:

            if keyword.arg == name:

                return AssignmentTracker.resolve(
                    keyword.value,
                    bindings
                )

        return None

    @staticmethod
    def is_boolean(expression, expected):

        return (
            isinstance(expression, ast.Constant)
            and expression.value is expected
        )

class ImportedSymbolResolver:

    @staticmethod
    def build_import_map(tree):

        imports = {}

        # Restrict this helper to module-level imports.

        for node in tree.body:

            if isinstance(node, ast.Import):

                for alias in node.names:

                    if alias.asname:

                        imports[alias.asname] = alias.name

                    else:

                        root = alias.name.split(".")[0]

                        imports[root] = root

            elif isinstance(node, ast.ImportFrom):

                if node.level != 0 or not node.module:

                    continue

                for alias in node.names:

                    if alias.name == "*":

                        continue

                    local_name = (
                        alias.asname or alias.name
                    )

                    imports[local_name] = (
                        f"{node.module}.{alias.name}"
                    )

        return imports

    @classmethod
    def resolve(cls, expression, imports):

        if isinstance(expression, ast.Name):

            return imports.get(expression.id)

        if isinstance(expression, ast.Attribute):

            parent = cls.resolve(
                expression.value,
                imports
            )

            if parent:

                return f"{parent}.{expression.attr}"

        return None

class DeserializationAnalyzer:

    def analyze(
        self,
        function_name,
        call,
        bindings,
        imports
    ):

        if function_name in UNSAFE_PICKLE_FUNCTIONS:

            return ConfigurationIssue(
                node=call,

                issue_type=(
                    ConfigurationIssueType.UNSAFE_PICKLE
                ),

                function_name=function_name,

                detail=(
                    "Potentially unsafe object "
                    "deserialization API"
                )
            )

        if function_name in UNSAFE_YAML_FUNCTIONS:

            return ConfigurationIssue(
                node=call,

                issue_type=(
                    ConfigurationIssueType.UNSAFE_YAML
                ),

                function_name=function_name,

                detail="Unsafe YAML loading API"
            )

        if function_name not in (
            CONFIGURABLE_YAML_FUNCTIONS
        ):

            return None

        loader = get_call_argument(
            call,
            position=1,
            keyword="Loader"
        )

        if loader is None:

            # Loader defaults depend on PyYAML version.

            return None

        expression = AssignmentTracker.resolve(
            loader,
            bindings
        )

        loader_name = ImportedSymbolResolver.resolve(
            expression,
            imports
        )

        if loader_name not in UNSAFE_YAML_LOADERS:

            return None

        return ConfigurationIssue(
            node=call,

            issue_type=(
                ConfigurationIssueType.UNSAFE_YAML
            ),

            function_name=function_name,

            detail="Unsafe YAML loader selected"
        )

class TransportSecurityAnalyzer:

    def analyze(
        self,
        function_name,
        call,
        bindings
    ):

        if function_name in UNVERIFIED_SSL_FUNCTIONS:

            return ConfigurationIssue(
                node=call,

                issue_type=(
                    ConfigurationIssueType.DISABLED_SSL
                ),

                function_name=function_name,

                detail="Unverified SSL context creation"
            )

        if function_name not in (
            HTTP_VERIFICATION_FUNCTIONS
        ):

            return None

        verify = ConfigurationValueResolver.get_keyword(
            call,
            "verify",
            bindings
        )

        if not ConfigurationValueResolver.is_boolean(
            verify,
            False
        ):

            return None

        return ConfigurationIssue(
            node=call,

            issue_type=(
                ConfigurationIssueType.DISABLED_SSL
            ),

            function_name=function_name,

            detail="Certificate verification disabled"
        )

class DebugConfigurationAnalyzer:

    def analyze(
        self,
        function_name,
        call,
        bindings
    ):

        if function_name not in (
            DEBUG_CONFIGURATION_FUNCTIONS
        ):

            return None

        keyword = (
            "DEBUG"

            if function_name == (
                "django.conf.settings.configure"
            )

            else "debug"
        )

        debug = ConfigurationValueResolver.get_keyword(
            call,
            keyword,
            bindings
        )

        if not ConfigurationValueResolver.is_boolean(
            debug,
            True
        ):

            return None

        return ConfigurationIssue(
            node=call,

            issue_type=(
                ConfigurationIssueType.DEBUG_ENABLED
            ),

            function_name=function_name,

            detail="Application debug mode enabled"
        )

class XMLSecurityAnalyzer:

    def analyze(
        self,
        function_name,
        call,
        bindings
    ):

        if function_name not in XML_PARSER_FUNCTIONS:

            return None

        resolve_entities = (
            ConfigurationValueResolver.get_keyword(
                call,
                "resolve_entities",
                bindings
            )
        )

        if not ConfigurationValueResolver.is_boolean(
            resolve_entities,
            True
        ):

            return None

        return ConfigurationIssue(
            node=call,

            issue_type=(
                ConfigurationIssueType.UNSAFE_XML
            ),

            function_name=function_name,

            detail=(
                "XML parser entity resolution "
                "explicitly enabled"
            )
        )

class TemporaryFileAnalyzer:

    def analyze(self, function_name, call):

        if function_name not in (
            INSECURE_TEMP_FILE_FUNCTIONS
        ):

            return None

        return ConfigurationIssue(
            node=call,

            issue_type=(
                ConfigurationIssueType.INSECURE_TEMP_FILE
            ),

            function_name=function_name,

            detail=(
                "Temporary filename generated "
                "without atomic file creation"
            )
        )

class ConfigurationAnalyzer:

    def __init__(self):

        self.tracker = AssignmentTracker()

        self.deserialization = DeserializationAnalyzer()

        self.transport = TransportSecurityAnalyzer()

        self.debug = DebugConfigurationAnalyzer()

        self.xml = XMLSecurityAnalyzer()

        self.temporary_file = TemporaryFileAnalyzer()

    def analyze(
        self,
        tree: ast.Module
    ) -> list[ConfigurationIssue]:

        if not isinstance(tree, ast.Module):

            raise TypeError(
                "Expected a Python module AST"
            )

        imports = (
            ImportedSymbolResolver.build_import_map(tree)
        )

        tracked_calls = {
            id(item.node): item.bindings

            for item in self.tracker.discover(tree)
        }

        issues = []

        for resolved in FunctionCallDiscovery().discover(
            tree
        ):

            if resolved.resolution != CallResolution.IMPORT:

                continue

            call = resolved.node

            function_name = resolved.qualified_name

            bindings = tracked_calls.get(
                id(call),
                {}
            )

            candidates = [

                self.deserialization.analyze(
                    function_name,
                    call,
                    bindings,
                    imports
                ),

                self.transport.analyze(
                    function_name,
                    call,
                    bindings
                ),

                self.debug.analyze(
                    function_name,
                    call,
                    bindings
                ),

                self.xml.analyze(
                    function_name,
                    call,
                    bindings
                ),

                self.temporary_file.analyze(
                    function_name,
                    call
                )
            ]

            issues.extend(
                issue

                for issue in candidates

                if issue is not None
            )

        return sorted(
            issues,

            key=lambda issue: (
                issue.node.lineno,
                issue.node.col_offset,
                issue.issue_type.value
            )
        )