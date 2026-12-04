from app.core.performance_policy import (
    NESTED_LOOP_RULE_ID,
    EXCESSIVE_LOOP_NESTING_RULE_ID,
    LINEAR_MEMBERSHIP_RULE_ID,
    REPEATED_SORTING_RULE_ID,
    REPEATED_COLLECTION_OPERATION_RULE_ID,
    STRING_CONCATENATION_RULE_ID,
)

from app.metrics.algorithmic_analysis import (
    AlgorithmicAnalyzer,
    AlgorithmicPatternType,
)

from app.rules.base import RuleMetadata

from app.rules.performance.base import (
    BasePerformanceRule,
)

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence,
    FindingLocation,
    FindingEvidence,
)

from app.schemas.performance import (
    PerformanceDimension,
    PerformanceImpact,
    ComplexityEstimate,
)


class BaseAlgorithmicRule(BasePerformanceRule):

    pattern_type: AlgorithmicPatternType

    rule_id: str
    rule_name: str
    rule_description: str

    finding_type = FindingType.INEFFICIENT_ALGORITHM

    severity = FindingSeverity.MEDIUM
    confidence = FindingConfidence.MEDIUM

    performance_dimension = (
        PerformanceDimension.ALGORITHMIC
    )

    performance_impacts = (
        PerformanceImpact.CPU,
        PerformanceImpact.LATENCY,
    )

    time_complexity = ComplexityEstimate.UNKNOWN

    recommendation: str

    @property
    def dimension(self):
        return self.performance_dimension

    @property
    def metadata(self):
        return RuleMetadata(
            rule_id=self.rule_id,
            name=self.rule_name,
            description=self.rule_description,
            category=FindingCategory.PERFORMANCE,
            finding_type=self.finding_type,
            default_severity=self.severity,
        )

    def analyze(self, context):
        parsed_file = context.parsed_file

        patterns = AlgorithmicAnalyzer().analyze(
            parsed_file.tree
        )

        findings = []

        for pattern in patterns:
            if pattern.pattern_type != self.pattern_type:
                continue

            finding = self.create_performance_finding(
                location=FindingLocation(
                    file_path=parsed_file.path,
                    start_line=pattern.line_number,
                    end_line=pattern.end_line,
                    start_column=pattern.column,
                    symbol=pattern.symbol,
                ),

                description=self.rule_description,

                recommendation=self.recommendation,

                confidence=self.confidence,

                impacts=list(
                    self.performance_impacts
                ),

                time_complexity=self.time_complexity,

                loop_depth=pattern.loop_depth,

                evidence=[
                    FindingEvidence(
                        description=(
                            f"Detected operation: "
                            f"{pattern.operation}"
                        ),
                    ),
                    FindingEvidence(
                        description=(
                            "Variable iteration nesting depth"
                        ),
                        metric_name="loop_depth",
                        observed_value=pattern.loop_depth,
                    ),
                ],
            )

            findings.append(finding)

        return findings


class NestedLoopRule(BaseAlgorithmicRule):

    rule_id = NESTED_LOOP_RULE_ID

    rule_name = "Potentially inefficient nested loops"

    pattern_type = AlgorithmicPatternType.NESTED_LOOP

    rule_description = (
        "Nested variable-size iteration may multiply "
        "the number of operations as input sizes grow. "
        "If both loops independently traverse n items, "
        "the pattern may exhibit quadratic growth."
    )

    recommendation = (
        "Review whether the nested iteration is necessary. "
        "Consider dictionary indexing, set membership, "
        "grouping, or a more suitable algorithm. "
        "Verify complexity using representative inputs."
    )


class ExcessiveLoopNestingRule(BaseAlgorithmicRule):

    rule_id = EXCESSIVE_LOOP_NESTING_RULE_ID

    rule_name = "Excessive loop nesting"

    pattern_type = (
        AlgorithmicPatternType.EXCESSIVE_LOOP_NESTING
    )

    severity = FindingSeverity.HIGH

    rule_description = (
        "Three or more nested variable-size iterations "
        "may cause significant computational growth. "
        "Independent loops over n items can exhibit "
        "cubic or greater growth."
    )

    recommendation = (
        "Review the algorithm and its input constraints. "
        "Consider precomputed indexes, grouping, "
        "dynamic programming, or another algorithm "
        "that avoids unnecessary combinations."
    )


class LinearMembershipRule(BaseAlgorithmicRule):

    rule_id = LINEAR_MEMBERSHIP_RULE_ID

    rule_name = "Repeated linear membership search"

    pattern_type = (
        AlgorithmicPatternType.LINEAR_MEMBERSHIP
    )

    finding_type = (
        FindingType.INEFFICIENT_DATA_STRUCTURE
    )

    rule_description = (
        "Membership testing against a list or tuple "
        "inside iteration can repeatedly perform "
        "linear searches."
    )

    recommendation = (
        "Consider converting the collection to a set "
        "outside the loop when its elements are hashable "
        "and membership semantics can be preserved."
    )


class RepeatedSortingRule(BaseAlgorithmicRule):

    rule_id = REPEATED_SORTING_RULE_ID

    rule_name = "Sorting inside a loop"

    pattern_type = (
        AlgorithmicPatternType.REPEATED_SORTING
    )

    finding_type = FindingType.REDUNDANT_COMPUTATION

    performance_dimension = (
        PerformanceDimension.REDUNDANCY
    )

    confidence = FindingConfidence.LOW

    rule_description = (
        "A sorting operation inside iteration may "
        "repeatedly sort the same collection."
    )

    recommendation = (
        "Determine whether the collection or sorting "
        "criteria change between iterations. If they "
        "remain unchanged, sort once outside the loop "
        "and reuse the result."
    )


class RepeatedCollectionOperationRule(
    BaseAlgorithmicRule
):

    rule_id = REPEATED_COLLECTION_OPERATION_RULE_ID

    rule_name = "Repeated collection operation"

    pattern_type = (
        AlgorithmicPatternType.REPEATED_COLLECTION_OPERATION
    )

    finding_type = FindingType.REDUNDANT_COMPUTATION

    performance_dimension = (
        PerformanceDimension.REDUNDANCY
    )

    confidence = FindingConfidence.LOW

    rule_description = (
        "A collection traversal or conversion inside "
        "iteration may repeat unnecessary computation "
        "or memory allocation."
    )

    recommendation = (
        "Check whether the operation depends on values "
        "that change during iteration. If it is invariant "
        "and has no relevant side effects, compute it "
        "once outside the loop."
    )


class StringConcatenationRule(BaseAlgorithmicRule):

    rule_id = STRING_CONCATENATION_RULE_ID

    rule_name = "Repeated string concatenation"

    pattern_type = (
        AlgorithmicPatternType.STRING_CONCATENATION
    )

    finding_type = (
        FindingType.INEFFICIENT_STRING_OPERATION
    )

    severity = FindingSeverity.LOW

    confidence = FindingConfidence.LOW

    performance_impacts = (
        PerformanceImpact.CPU,
        PerformanceImpact.MEMORY,
    )

    rule_description = (
        "Repeated string concatenation inside a loop "
        "may cause unnecessary allocations and copying."
    )

    recommendation = (
        "Consider collecting string fragments and "
        "joining them once using str.join, or use "
        "io.StringIO for incremental text construction. "
        "Benchmark before changing optimized code."
    )