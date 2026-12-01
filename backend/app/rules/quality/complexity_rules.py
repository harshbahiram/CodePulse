from app.rules.base import (
    BaseRule,
    RuleMetadata,
    RuleContext
)

from app.metrics.function_discovery import (
    FunctionDiscovery
)

from app.metrics.complexity import (
    ComplexityCalculator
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
    MAX_CYCLOMATIC_COMPLEXITY,
    MAX_COGNITIVE_COMPLEXITY
)

class CyclomaticComplexityRule(BaseRule):

    def __init__(
        self,
        threshold: int = MAX_CYCLOMATIC_COMPLEXITY
    ):

        if threshold < 1:

            raise ValueError(
                "Cyclomatic threshold must be positive"
            )

        self.threshold = threshold

    @property
    def metadata(self) -> RuleMetadata:

        return RuleMetadata(
            rule_id="CQ-001",

            name="Excessive cyclomatic complexity",

            description=(
                "Detects functions with excessive "
                "control-flow complexity"
            ),

            category=FindingCategory.CODE_QUALITY,

            finding_type=FindingType.COMPLEXITY,

            default_severity=FindingSeverity.MEDIUM
        )

    def analyze(
        self,
        context: RuleContext
    ) -> list[Finding]:

        functions = FunctionDiscovery().discover(
            context.parsed_file.tree
        )

        calculator = ComplexityCalculator()

        findings = []

        for function in functions:

            metrics = calculator.calculate(
                function.node
            )

            complexity = (
                metrics.cyclomatic_complexity
            )

            if complexity <= self.threshold:

                continue

            severity = (
                FindingSeverity.HIGH
                if complexity > self.threshold * 2
                else FindingSeverity.MEDIUM
            )

            findings.append(
                self.create_finding(
                    location=FindingLocation(
                        file_path=context.parsed_file.path,

                        start_line=function.node.lineno,

                        end_line=function.node.end_lineno,

                        start_column=function.node.col_offset,

                        end_column=function.node.end_col_offset,

                        symbol=function.qualified_name
                    ),

                    description=(
                        f"Function has cyclomatic "
                        f"complexity of {complexity}, "
                        f"exceeding the configured "
                        f"threshold of {self.threshold}."
                    ),

                    recommendation=(
                        "Split complex control flow into "
                        "smaller functions and simplify "
                        "conditional logic where practical."
                    ),

                    evidence=[
                        FindingEvidence(
                            description=(
                                "Cyclomatic complexity "
                                "exceeds threshold"
                            ),

                            metric_name=(
                                "cyclomatic_complexity"
                            ),

                            observed_value=complexity,

                            threshold_value=self.threshold
                        )
                    ],

                    severity=severity,

                    confidence=FindingConfidence.HIGH
                )
            )

        return findings

class CognitiveComplexityRule(BaseRule):

    def __init__(
        self,
        threshold: int = MAX_COGNITIVE_COMPLEXITY
    ):

        if threshold < 1:

            raise ValueError(
                "Cognitive threshold must be positive"
            )

        self.threshold = threshold

    @property
    def metadata(self) -> RuleMetadata:

        return RuleMetadata(
            rule_id="CQ-002",

            name="Excessive cognitive complexity",

            description=(
                "Detects functions with difficult "
                "to understand control flow"
            ),

            category=FindingCategory.CODE_QUALITY,

            finding_type=FindingType.COMPLEXITY,

            default_severity=FindingSeverity.MEDIUM
        )

    def analyze(
        self,
        context: RuleContext
    ) -> list[Finding]:

        functions = FunctionDiscovery().discover(
            context.parsed_file.tree
        )

        calculator = ComplexityCalculator()

        findings = []

        for function in functions:

            metrics = calculator.calculate(
                function.node
            )

            complexity = (
                metrics.cognitive_complexity
            )

            if complexity <= self.threshold:

                continue

            severity = (
                FindingSeverity.HIGH
                if complexity > self.threshold * 2
                else FindingSeverity.MEDIUM
            )

            findings.append(
                self.create_finding(
                    location=FindingLocation(
                        file_path=context.parsed_file.path,

                        start_line=function.node.lineno,

                        end_line=function.node.end_lineno,

                        start_column=function.node.col_offset,

                        end_column=function.node.end_col_offset,

                        symbol=function.qualified_name
                    ),

                    description=(
                        f"Function has cognitive "
                        f"complexity of {complexity}, "
                        f"exceeding the configured "
                        f"threshold of {self.threshold}."
                    ),

                    recommendation=(
                        "Reduce nested control structures, "
                        "consider guard clauses and extract "
                        "independent logic into smaller "
                        "functions where appropriate."
                    ),

                    evidence=[
                        FindingEvidence(
                            description=(
                                "Cognitive complexity "
                                "exceeds threshold"
                            ),

                            metric_name=(
                                "cognitive_complexity"
                            ),

                            observed_value=complexity,

                            threshold_value=self.threshold
                        )
                    ],

                    severity=severity,

                    confidence=FindingConfidence.MEDIUM
                )
            )

        return findings