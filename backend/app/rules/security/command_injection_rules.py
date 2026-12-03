from abc import abstractmethod

from app.rules.base import (
    RuleContext,
    RuleMetadata
)

from app.rules.security.base import BaseSecurityRule

from app.metrics.command_analysis import (
    CommandExecution,
    CommandExecutionAnalyzer,
    ShellMode
)

from app.core.security_policy import (
    SUBPROCESS_COMMAND_FUNCTIONS
)

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence,
    FindingLocation,
    FindingEvidence
)

class BaseCommandInjectionRule(BaseSecurityRule):

    @property
    def cwe_ids(self):

        return ("CWE-78",)

    @abstractmethod
    def matches(
        self,
        execution: CommandExecution
    ) -> bool:

        raise NotImplementedError

    def get_severity(
        self,
        execution: CommandExecution
    ) -> FindingSeverity:

        if not execution.is_dynamic:

            return FindingSeverity.LOW

        return self.metadata.default_severity

    def get_confidence(
        self,
        execution: CommandExecution
    ) -> FindingConfidence:

        if execution.shell_mode == ShellMode.UNKNOWN:

            return FindingConfidence.LOW

        return FindingConfidence.MEDIUM

    def analyze(self, context: RuleContext):

        executions = CommandExecutionAnalyzer().analyze(
            context.parsed_file.tree
        )

        findings = []

        for execution in executions:

            if not self.matches(execution):

                continue

            node = execution.node

            findings.append(
                self.create_security_finding(
                    location=FindingLocation(
                        file_path=context.parsed_file.path,

                        start_line=node.lineno,

                        end_line=node.end_lineno,

                        start_column=node.col_offset,

                        end_column=node.end_col_offset,

                        symbol=execution.function_name
                    ),

                    description=(
                        "A potentially unsafe operating "
                        "system command execution pattern "
                        "was detected. Review whether "
                        "untrusted input can influence "
                        "the command or shell configuration."
                    ),

                    recommendation=(
                        "Avoid shell-based execution where "
                        "possible. Use a fixed trusted "
                        "executable, validated argument lists "
                        "and shell=False. Review platform "
                        "specific execution behavior."
                    ),

                    severity=self.get_severity(
                        execution
                    ),

                    confidence=self.get_confidence(
                        execution
                    ),

                    evidence=[
                        FindingEvidence(
                            description=(
                                "Execution function: "
                                + execution.function_name
                            )
                        ),

                        FindingEvidence(
                            description=(
                                "Command construction: "
                                + execution.construction_type.value
                            )
                        ),

                        FindingEvidence(
                            description=(
                                "Shell mode: "
                                + execution.shell_mode.value
                            )
                        )
                    ]
                )
            )

        return findings

class UnsafeOSSystemRule(BaseCommandInjectionRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="SEC-016",

            name="Potentially unsafe os.system usage",

            description=(
                "Detects operating system commands "
                "executed through os.system."
            ),

            category=FindingCategory.SECURITY,

            finding_type=FindingType.COMMAND_INJECTION,

            default_severity=FindingSeverity.HIGH
        )

    def matches(self, execution):

        return execution.function_name == "os.system"

class SubprocessShellRule(BaseCommandInjectionRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="SEC-017",

            name="Potentially unsafe subprocess shell configuration",

            description=(
                "Detects subprocess shell execution "
                "with static commands or unresolved "
                "shell configuration."
            ),

            category=FindingCategory.SECURITY,

            finding_type=FindingType.COMMAND_INJECTION,

            default_severity=FindingSeverity.MEDIUM
        )

    def matches(self, execution):

        if execution.function_name not in (
            SUBPROCESS_COMMAND_FUNCTIONS
        ):

            return False

        if execution.shell_mode == ShellMode.UNKNOWN:

            return True

        return (
            execution.uses_shell

            and not execution.is_dynamic
        )

    def get_severity(self, execution):

        return FindingSeverity.MEDIUM

class DynamicShellCommandRule(BaseCommandInjectionRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="SEC-018",

            name="Potential command injection through dynamic shell command",

            description=(
                "Detects dynamically constructed "
                "commands passed to subprocess "
                "functions using a shell."
            ),

            category=FindingCategory.SECURITY,

            finding_type=FindingType.COMMAND_INJECTION,

            default_severity=FindingSeverity.HIGH
        )

    def matches(self, execution):

        return (
            execution.function_name
            in SUBPROCESS_COMMAND_FUNCTIONS

            and execution.uses_shell

            and execution.is_dynamic
        )

class UnsafeOSPopenRule(BaseCommandInjectionRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="SEC-019",

            name="Potentially unsafe os.popen usage",

            description=(
                "Detects shell-based command "
                "execution through os.popen."
            ),

            category=FindingCategory.SECURITY,

            finding_type=FindingType.COMMAND_INJECTION,

            default_severity=FindingSeverity.HIGH
        )

    def matches(self, execution):

        return execution.function_name == "os.popen"