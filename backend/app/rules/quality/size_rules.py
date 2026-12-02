from abc import abstractmethod

from app.rules.base import (
    BaseRule,
    RuleContext,
    RuleMetadata
)

from app.metrics.function_discovery import (
    FunctionDiscovery
)

from app.metrics.class_discovery import (
    ClassDiscovery
)

from app.metrics.size_metrics import (
    FunctionSizeCalculator,
    FunctionSizeMetrics,
    ClassSizeCalculator,
    ClassSizeMetrics,
    discover_method_nodes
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
    MAX_FUNCTION_LINES,
    MAX_FUNCTION_PARAMETERS,
    MAX_CLASS_LINES,
    MAX_CLASS_METHODS
)

class BaseSizeRule(BaseRule):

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

    def _build_finding(
        self,
        *,
        path,
        target,
        observed_value
    ) -> Finding:

        node = target.node

        severity = (
            FindingSeverity.MEDIUM
            if observed_value > self.threshold * 2
            else FindingSeverity.LOW
        )

        return self.create_finding(
            location=FindingLocation(
                file_path=path,

                start_line=node.lineno,

                end_line=node.end_lineno,

                start_column=node.col_offset,

                end_column=node.end_col_offset,

                symbol=target.qualified_name
            ),

            description=(
                f"Measured {self.metric_name} is "
                f"{observed_value}, exceeding the "
                f"configured threshold of "
                f"{self.threshold}."
            ),

            recommendation=self.recommendation,

            evidence=[
                FindingEvidence(
                    description=(
                        "Size metric exceeds threshold"
                    ),

                    metric_name=self.metric_name,

                    observed_value=observed_value,

                    threshold_value=self.threshold
                )
            ],

            severity=severity,

            confidence=FindingConfidence.HIGH
        )

class BaseFunctionSizeRule(BaseSizeRule):

    @abstractmethod
    def get_value(
        self,
        metrics: FunctionSizeMetrics
    ) -> int:

        raise NotImplementedError

    def analyze(
        self,
        context: RuleContext
    ) -> list[Finding]:

        tree = context.parsed_file.tree

        functions = FunctionDiscovery().discover(
            tree
        )

        method_nodes = discover_method_nodes(tree)

        calculator = FunctionSizeCalculator()

        findings = []

        for function in functions:

            metrics = calculator.calculate(
                function.node,

                is_method=(
                    function.node in method_nodes
                )
            )

            observed_value = self.get_value(
                metrics
            )

            if observed_value <= self.threshold:

                continue

            findings.append(
                self._build_finding(
                    path=context.parsed_file.path,

                    target=function,

                    observed_value=observed_value
                )
            )

        return findings

class BaseClassSizeRule(BaseSizeRule):

    @abstractmethod
    def get_value(
        self,
        metrics: ClassSizeMetrics
    ) -> int:

        raise NotImplementedError

    def analyze(
        self,
        context: RuleContext
    ) -> list[Finding]:

        classes = ClassDiscovery().discover(
            context.parsed_file.tree
        )

        calculator = ClassSizeCalculator()

        findings = []

        for target in classes:

            metrics = calculator.calculate(
                target.node
            )

            observed_value = self.get_value(
                metrics
            )

            if observed_value <= self.threshold:

                continue

            findings.append(
                self._build_finding(
                    path=context.parsed_file.path,

                    target=target,

                    observed_value=observed_value
                )
            )

        return findings

class FunctionLengthRule(BaseFunctionSizeRule):

    def __init__(
        self,
        threshold: int = MAX_FUNCTION_LINES
    ):

        super().__init__(threshold)

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="CQ-003",

            name="Excessive function length",

            description=(
                "Detects functions exceeding the "
                "configured source line threshold"
            ),

            category=FindingCategory.CODE_QUALITY,

            finding_type=FindingType.MAINTAINABILITY,

            default_severity=FindingSeverity.LOW
        )

    @property
    def metric_name(self):

        return "function_lines"

    @property
    def recommendation(self):

        return (
            "Review the function's responsibilities "
            "and extract independent logic into "
            "smaller focused functions."
        )

    def get_value(self, metrics):

        return metrics.total_lines

class FunctionParameterRule(BaseFunctionSizeRule):

    def __init__(
        self,
        threshold: int = MAX_FUNCTION_PARAMETERS
    ):

        super().__init__(threshold)

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="CQ-004",

            name="Too many function parameters",

            description=(
                "Detects functions with excessive "
                "declared parameters"
            ),

            category=FindingCategory.CODE_QUALITY,

            finding_type=FindingType.MAINTAINABILITY,

            default_severity=FindingSeverity.LOW
        )

    @property
    def metric_name(self):

        return "function_parameters"

    @property
    def recommendation(self):

        return (
            "Review the function interface. "
            "Consider grouping related parameters "
            "into a meaningful data object or "
            "separating unrelated responsibilities."
        )

    def get_value(self, metrics):

        return metrics.total_parameters

class ClassLengthRule(BaseClassSizeRule):

    def __init__(
        self,
        threshold: int = MAX_CLASS_LINES
    ):

        super().__init__(threshold)

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="CQ-005",

            name="Excessive class length",

            description=(
                "Detects classes exceeding the "
                "configured source line threshold"
            ),

            category=FindingCategory.CODE_QUALITY,

            finding_type=FindingType.MAINTAINABILITY,

            default_severity=FindingSeverity.LOW
        )

    @property
    def metric_name(self):

        return "class_lines"

    @property
    def recommendation(self):

        return (
            "Review class cohesion and separate "
            "unrelated responsibilities into "
            "smaller collaborating classes."
        )

    def get_value(self, metrics):

        return metrics.total_lines

class ClassMethodCountRule(BaseClassSizeRule):

    def __init__(
        self,
        threshold: int = MAX_CLASS_METHODS
    ):

        super().__init__(threshold)

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="CQ-006",

            name="Too many class methods",

            description=(
                "Detects classes containing excessive "
                "direct method definitions"
            ),

            category=FindingCategory.CODE_QUALITY,

            finding_type=FindingType.MAINTAINABILITY,

            default_severity=FindingSeverity.LOW
        )

    @property
    def metric_name(self):

        return "class_methods"

    @property
    def recommendation(self):

        return (
            "Review whether the class has multiple "
            "unrelated responsibilities. Consider "
            "splitting cohesive groups of methods "
            "into separate components."
        )

    def get_value(self, metrics):

        return metrics.total_methods

