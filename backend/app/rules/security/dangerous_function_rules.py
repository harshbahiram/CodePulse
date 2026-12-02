import ast

from abc import abstractmethod

from app.rules.base import (
    RuleContext,
    RuleMetadata
)

from app.rules.security.base import BaseSecurityRule

from app.metrics.call_discovery import (
    FunctionCallDiscovery,
    CallResolution,
    ArgumentKind,
    get_call_argument,
    classify_argument
)

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence,
    FindingLocation,
    FindingEvidence
)

class BaseDangerousFunctionRule(BaseSecurityRule):

    @property
    @abstractmethod
    def target_functions(self) -> frozenset[str]:

        raise NotImplementedError

    @property
    @abstractmethod
    def recommendation(self) -> str:

        raise NotImplementedError

    @property
    def argument_keyword(self) -> str | None:

        return None

    def should_report(
        self,
        argument_kind: ArgumentKind
    ) -> bool:

        return argument_kind != ArgumentKind.MISSING

    def get_severity(
        self,
        argument_kind: ArgumentKind
    ) -> FindingSeverity:

        if argument_kind == ArgumentKind.LITERAL:

            return FindingSeverity.LOW

        return self.metadata.default_severity

    def analyze(self, context: RuleContext):

        discovery = FunctionCallDiscovery()

        calls = discovery.discover(
            context.parsed_file.tree
        )

        findings = []

        for call in calls:

            if call.resolution == CallResolution.UNRESOLVED:

                continue

            if call.qualified_name not in self.target_functions:

                continue

            argument = get_call_argument(
                call.node,

                position=0,

                keyword=self.argument_keyword
            )

            argument_kind = classify_argument(
                argument
            )

            if not self.should_report(argument_kind):

                continue

            severity = self.get_severity(
                argument_kind
            )

            findings.append(
                self.create_security_finding(
                    location=FindingLocation(
                        file_path=context.parsed_file.path,

                        start_line=call.node.lineno,

                        end_line=call.node.end_lineno,

                        start_column=call.node.col_offset,

                        end_column=call.node.end_col_offset,

                        symbol=call.qualified_name
                    ),

                    description=(
                        "A potentially dangerous Python "
                        "function was detected. Its security "
                        "impact depends on argument origin "
                        "and execution context."
                    ),

                    recommendation=self.recommendation,

                    severity=severity,

                    confidence=(
                        FindingConfidence.MEDIUM
                    ),

                    evidence=[
                        FindingEvidence(
                            description=(
                                f"Resolved function: "
                                f"{call.qualified_name}"
                            )
                        ),

                        FindingEvidence(
                            description=(
                                f"Argument classification: "
                                f"{argument_kind.value}"
                            )
                        )
                    ]
                )
            )

        return findings

class UnsafeEvalRule(BaseDangerousFunctionRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="SEC-008",

            name="Potentially unsafe eval usage",

            description=(
                "Detects calls to Python's dynamic "
                "expression evaluation function."
            ),

            category=FindingCategory.SECURITY,

            finding_type=FindingType.DANGEROUS_FUNCTION,

            default_severity=FindingSeverity.HIGH
        )

    @property
    def cwe_ids(self):

        return ("CWE-95",)

    @property
    def target_functions(self):

        return frozenset({
            "builtins.eval"
        })

    @property
    def argument_keyword(self):

        return "source"

    @property
    def recommendation(self):

        return (
            "Avoid evaluating dynamically constructed "
            "expressions. Use explicit parsing, validated "
            "operations or a restricted expression parser. "
            "For bounded Python literal data, consider "
            "ast.literal_eval where appropriate."
        )

class UnsafeExecRule(BaseDangerousFunctionRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="SEC-009",

            name="Potentially unsafe exec usage",

            description=(
                "Detects calls to Python's dynamic "
                "code execution function."
            ),

            category=FindingCategory.SECURITY,

            finding_type=FindingType.DANGEROUS_FUNCTION,

            default_severity=FindingSeverity.HIGH
        )

    @property
    def cwe_ids(self):

        return ("CWE-95",)

    @property
    def target_functions(self):

        return frozenset({
            "builtins.exec"
        })

    @property
    def argument_keyword(self):

        return "source"

    @property
    def recommendation(self):

        return (
            "Avoid executing dynamically constructed "
            "Python code. Replace dynamic execution with "
            "explicit functions, validated dispatch tables "
            "or predefined operations."
        )

class UnsafeExecRule(BaseDangerousFunctionRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="SEC-009",

            name="Potentially unsafe exec usage",

            description=(
                "Detects calls to Python's dynamic "
                "code execution function."
            ),

            category=FindingCategory.SECURITY,

            finding_type=FindingType.DANGEROUS_FUNCTION,

            default_severity=FindingSeverity.HIGH
        )

    @property
    def cwe_ids(self):

        return ("CWE-95",)

    @property
    def target_functions(self):

        return frozenset({
            "builtins.exec"
        })

    @property
    def argument_keyword(self):

        return "source"

    @property
    def recommendation(self):

        return (
            "Avoid executing dynamically constructed "
            "Python code. Replace dynamic execution with "
            "explicit functions, validated dispatch tables "
            "or predefined operations."
        )

class DynamicCompileRule(BaseDangerousFunctionRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="SEC-010",

            name="Potentially unsafe dynamic compilation",

            description=(
                "Detects compilation of dynamically "
                "constructed Python source."
            ),

            category=FindingCategory.SECURITY,

            finding_type=FindingType.DANGEROUS_FUNCTION,

            default_severity=FindingSeverity.MEDIUM
        )

    @property
    def cwe_ids(self):

        return ("CWE-95",)

    @property
    def target_functions(self):

        return frozenset({
            "builtins.compile"
        })

    @property
    def argument_keyword(self):

        return "source"

    def should_report(
        self,
        argument_kind: ArgumentKind
    ) -> bool:

        return argument_kind == ArgumentKind.DYNAMIC

    @property
    def recommendation(self):

        return (
            "Review the origin of dynamically compiled "
            "source. Avoid compiling untrusted input and "
            "ensure generated code cannot reach execution "
            "without appropriate security controls."
        )

class UnsafeDynamicImportRule(
    BaseDangerousFunctionRule
):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="SEC-011",

            name="Potentially unsafe dynamic import",

            description=(
                "Detects dynamic module imports using "
                "non-literal module names."
            ),

            category=FindingCategory.SECURITY,

            finding_type=FindingType.DANGEROUS_FUNCTION,

            default_severity=FindingSeverity.MEDIUM
        )

    @property
    def cwe_ids(self):

        return ("CWE-470",)

    @property
    def target_functions(self):

        return frozenset({
            "builtins.__import__",

            "importlib.import_module"
        })

    @property
    def argument_keyword(self):

        return "name"

    def should_report(
        self,
        argument_kind: ArgumentKind
    ) -> bool:

        return argument_kind == ArgumentKind.DYNAMIC

    @property
    def recommendation(self):

        return (
            "Restrict dynamically imported modules to "
            "an explicit allowlist of trusted modules. "
            "Do not allow untrusted input to select "
            "arbitrary modules."
        )