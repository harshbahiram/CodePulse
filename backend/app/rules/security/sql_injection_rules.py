from abc import abstractmethod

from app.rules.base import (
    RuleContext,
    RuleMetadata
)

from app.rules.security.base import BaseSecurityRule

from app.metrics.sql_analysis import (
    SQLExecutionAnalyzer,
    SQLConstructionType
)

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence,
    FindingLocation,
    FindingEvidence
)

class BaseSQLInjectionRule(BaseSecurityRule):

    @property
    def cwe_ids(self):

        return ("CWE-89",)

    @property
    @abstractmethod
    def construction_types(self):

        raise NotImplementedError

    def matches(self, execution):

        return (
            execution.construction_type
            in self.construction_types
            and execution.contains_sql
        )

    def analyze(self, context: RuleContext):

        executions = SQLExecutionAnalyzer().analyze(
            context.parsed_file.tree
        )

        findings = []

        for execution in executions:

            if not self.matches(execution):
                continue

            node = execution.node

            confidence = (
                FindingConfidence.MEDIUM

                if execution.contains_sql

                else FindingConfidence.LOW
            )

            findings.append(
                self.create_security_finding(
                    location=FindingLocation(
                        file_path=context.parsed_file.path,
                        start_line=node.lineno,
                        end_line=node.end_lineno,
                        start_column=node.col_offset,
                        end_column=node.end_col_offset,
                        symbol=execution.method_name
                    ),

                    description=(
                        "A potentially unsafe SQL execution "
                        "pattern was detected. Review whether "
                        "untrusted input can influence the "
                        "SQL statement structure."
                    ),

                    recommendation=(
                        "Use the database driver's parameter "
                        "binding interface for data values. "
                        "Use trusted allowlists or supported "
                        "identifier composition APIs for "
                        "dynamic SQL identifiers."
                    ),

                    confidence=confidence,

                    evidence=[
                        FindingEvidence(
                            description=(
                                "SQL construction type: "
                                + execution.construction_type.value
                            )
                        ),

                        FindingEvidence(
                            description=(
                                "Database execution method: "
                                + execution.method_name
                            )
                        ),

                        FindingEvidence(
                            description=(
                                "Parameter argument present: "
                                + str(execution.has_parameters)
                            )
                        )
                    ]
                )
            )

        return findings

class SQLFStringRule(BaseSQLInjectionRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="SEC-012",

            name="Potential SQL injection through f-string",

            description=(
                "Detects interpolated SQL statements "
                "passed to execution methods."
            ),

            category=FindingCategory.SECURITY,

            finding_type=FindingType.SQL_INJECTION,

            default_severity=FindingSeverity.HIGH
        )

    @property
    def construction_types(self):

        return frozenset({
            SQLConstructionType.F_STRING
        })

class SQLConcatenationRule(BaseSQLInjectionRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="SEC-013",

            name="Potential SQL injection through concatenation",

            description=(
                "Detects SQL statements constructed "
                "using string concatenation."
            ),

            category=FindingCategory.SECURITY,

            finding_type=FindingType.SQL_INJECTION,

            default_severity=FindingSeverity.HIGH
        )

    @property
    def construction_types(self):

        return frozenset({
            SQLConstructionType.CONCATENATION
        })

class SQLFormattingRule(BaseSQLInjectionRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="SEC-014",

            name="Potential SQL injection through formatting",

            description=(
                "Detects SQL statements constructed "
                "using format or percent formatting."
            ),

            category=FindingCategory.SECURITY,

            finding_type=FindingType.SQL_INJECTION,

            default_severity=FindingSeverity.HIGH
        )

    @property
    def construction_types(self):

        return frozenset({
            SQLConstructionType.FORMAT,
            SQLConstructionType.PERCENT_FORMAT
        })

class DynamicSQLExecutionRule(BaseSQLInjectionRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="SEC-015",

            name="Potentially unsafe dynamic SQL execution",

            description=(
                "Detects database execution calls whose "
                "query construction cannot be resolved."
            ),

            category=FindingCategory.SECURITY,

            finding_type=FindingType.SQL_INJECTION,

            default_severity=FindingSeverity.MEDIUM
        )

    @property
    def construction_types(self):

        return frozenset({
            SQLConstructionType.DYNAMIC
        })

    def matches(self, execution):

        return (
            execution.construction_type
            == SQLConstructionType.DYNAMIC

            and execution.recognized_receiver

            and not execution.has_parameters
        )

