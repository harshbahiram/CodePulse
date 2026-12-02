from abc import abstractmethod

from app.rules.base import (
    BaseRule,
    RuleContext,
    RuleMetadata
)

from app.metrics.function_discovery import (
    FunctionDiscovery
)

from app.metrics.control_flow import (
    ControlFlowCalculator,
    ControlFlowMetrics
)

from app.metrics.mutable_defaults import (
    MutableDefaultAnalyzer
)

from app.schemas.finding import (
    Finding,
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence,
    FindingLocation,
    FindingEvidence
)

from app.core.quality_policy import (
    MAX_NESTING_DEPTH,
    MAX_RETURN_STATEMENTS
)

class BaseControlFlowRule(BaseRule):

    def __init__(self, threshold: int):

        if (
            isinstance(threshold, bool)

            or not isinstance(threshold, int)

            or threshold < 1
        ):

            raise ValueError(
                "Threshold must be a positive integer"
            )

        self.threshold = threshold

    @property
    @abstractmethod
    def metric_name(self) -> str:

        raise NotImplementedError

    @property
    @abstractmethod
    def recommendation(self) -> str:

        raise NotImplementedError

    @abstractmethod
    def get_value(
        self,
        metrics: ControlFlowMetrics
    ) -> int:

        raise NotImplementedError

    def analyze(
        self,
        context: RuleContext
    ) -> list[Finding]:

        functions = FunctionDiscovery().discover(
            context.parsed_file.tree
        )

        calculator = ControlFlowCalculator()

        findings = []

        for target in functions:

            metrics = calculator.calculate(
                target.node
            )

            value = self.get_value(metrics)

            if value <= self.threshold:

                continue

            node = target.node

            findings.append(
                self.create_finding(
                    location=FindingLocation(
                        file_path=(
                            context.parsed_file.path
                        ),

                        start_line=node.lineno,

                        end_line=node.end_lineno,

                        start_column=node.col_offset,

                        end_column=node.end_col_offset,

                        symbol=(
                            target.qualified_name[:500]
                        )
                    ),

                    description=(
                        f"Measured {self.metric_name} "
                        f"is {value}, exceeding the "
                        f"configured threshold of "
                        f"{self.threshold}."
                    ),

                    evidence=[
                        FindingEvidence(
                            description=(
                                "Control-flow metric "
                                "exceeds threshold"
                            ),

                            metric_name=self.metric_name,

                            observed_value=value,

                            threshold_value=(
                                self.threshold
                            )
                        )
                    ],

                    recommendation=self.recommendation,

                    confidence=FindingConfidence.HIGH
                )
            )

        return findings

class ExcessiveNestingRule(BaseControlFlowRule):

    def __init__(
        self,
        threshold: int = MAX_NESTING_DEPTH
    ):

        super().__init__(threshold)

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="CQ-010",

            name="Excessive nesting depth",

            description=(
                "Detects functions with deeply "
                "nested control-flow structures"
            ),

            category=FindingCategory.CODE_QUALITY,

            finding_type=FindingType.CODE_SMELL,

            default_severity=FindingSeverity.MEDIUM
        )

    @property
    def metric_name(self):

        return "nesting_depth"

    @property
    def recommendation(self):

        return (
            "Review deeply nested logic. Consider "
            "guard clauses, smaller functions or "
            "simplified conditional expressions "
            "where they preserve behavior."
        )

    def get_value(self, metrics):

        return metrics.max_nesting_depth

class MutableDefaultArgumentRule(BaseRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="CQ-011",

            name="Mutable default argument",

            description=(
                "Detects potentially shared mutable "
                "function default values"
            ),

            category=FindingCategory.CODE_QUALITY,

            finding_type=FindingType.POTENTIAL_BUG,

            default_severity=FindingSeverity.MEDIUM
        )

    def analyze(
        self,
        context: RuleContext
    ) -> list[Finding]:

        functions = FunctionDiscovery().discover(
            context.parsed_file.tree
        )

        analyzer = MutableDefaultAnalyzer()

        findings = []

        for target in functions:

            defaults = analyzer.analyze(
                target.node
            )

            for default in defaults:

                confidence = (
                    FindingConfidence.MEDIUM
                    if default.is_constructor
                    else FindingConfidence.HIGH
                )

                findings.append(
                    self.create_finding(
                        location=FindingLocation(
                            file_path=(
                                context.parsed_file.path
                            ),

                            start_line=(
                                default.start_line
                            ),

                            end_line=default.end_line,

                            start_column=(
                                default.start_column
                            ),

                            end_column=(
                                default.end_column
                            ),

                            symbol=(
                                f"{target.qualified_name}"
                                f".{default.parameter_name}"
                            )[:500]
                        ),

                        description=(
                            f"A {default.default_type} "
                            f"expression is used as a "
                            f"function default. Mutable "
                            f"defaults may retain state "
                            f"across function calls."
                        ),

                        evidence=[
                            FindingEvidence(
                                description=(
                                    "Potentially mutable "
                                    "default detected"
                                ),

                                metric_name=(
                                    "mutable_default"
                                ),

                                observed_value=1,

                                threshold_value=0
                            )
                        ],

                        recommendation=(
                            "If shared state is not "
                            "intentional, use None or "
                            "a dedicated sentinel and "
                            "initialize a fresh object "
                            "inside the function."
                        ),

                        confidence=confidence
                    )
                )

        return findings

class ExcessiveReturnRule(BaseControlFlowRule):

    def __init__(
        self,
        threshold: int = MAX_RETURN_STATEMENTS
    ):

        super().__init__(threshold)

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="CQ-012",

            name="Excessive return statements",

            description=(
                "Detects functions containing "
                "many explicit return statements"
            ),

            category=FindingCategory.CODE_QUALITY,

            finding_type=FindingType.CODE_SMELL,

            default_severity=FindingSeverity.LOW
        )

    @property
    def metric_name(self):

        return "return_statements"

    @property
    def recommendation(self):

        return (
            "Review whether the function has too "
            "many responsibilities or complex "
            "decision paths. Preserve useful guard "
            "clauses when they improve readability."
        )

    def get_value(self, metrics):

        return metrics.total_return_statements

