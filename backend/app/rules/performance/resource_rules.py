from app.core.performance_policy import (
    UNCLOSED_FILE_RULE_ID,
    UNCLOSED_CONNECTION_RULE_ID,
    UNMANAGED_HTTP_CLIENT_RULE_ID,
    EXCESSIVE_ALLOCATION_RULE_ID,
    REDUNDANT_COPY_RULE_ID,
    FULL_FILE_READ_RULE_ID,
    LARGE_ALLOCATION_THRESHOLD,
)

from app.metrics.resource_analysis import (
    ResourceAnalyzer,
    ResourcePatternType,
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
)


def resolve_dimension(*names):
    for name in names:
        member = PerformanceDimension.__members__.get(
            name
        )

        if member is not None:
            return member

    raise ValueError(
        "Required performance dimension is missing: "
        + ", ".join(names)
    )


class BaseResourcePerformanceRule(
    BasePerformanceRule
):

    rule_id: str
    rule_name: str
    rule_description: str
    pattern_type: ResourcePatternType
    recommendation: str

    finding_type = FindingType.RESOURCE_LEAK

    severity = FindingSeverity.MEDIUM
    confidence = FindingConfidence.LOW

    impacts = (
        PerformanceImpact.MEMORY,
    )

    dimension_names = (
        "RESOURCE_MANAGEMENT",
        "RESOURCE",
        "RESOURCES",
    )

    @property
    def dimension(self):
        return resolve_dimension(
            *self.dimension_names
        )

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

        patterns = ResourceAnalyzer().analyze(
            parsed_file.tree
        )

        findings = []

        for pattern in patterns:
            if pattern.pattern_type != self.pattern_type:
                continue

            evidence = [
                FindingEvidence(
                    description=(
                        "Detected operation: "
                        + pattern.operation
                    ),
                )
            ]

            if pattern.observed_value is not None:
                evidence.append(
                    FindingEvidence(
                        description=(
                            "Estimated collection element count"
                        ),
                        metric_name="collection_elements",
                        observed_value=pattern.observed_value,
                        threshold_value=(
                            LARGE_ALLOCATION_THRESHOLD
                        ),
                    )
                )

            findings.append(
                self.create_performance_finding(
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
                    impacts=list(self.impacts),
                    evidence=evidence,
                )
            )

        return findings


class UnclosedFileRule(
    BaseResourcePerformanceRule
):

    rule_id = UNCLOSED_FILE_RULE_ID

    rule_name = "Potentially unclosed file handle"

    pattern_type = ResourcePatternType.UNCLOSED_FILE

    impacts = (
        PerformanceImpact.MEMORY,
        PerformanceImpact.IO,
    )

    rule_description = (
        "A file resource has no recognized cleanup "
        "operation before the end of its scope."
    )

    recommendation = (
        "Use a context manager or ensure the file "
        "is closed through an appropriate finally "
        "block. Verify ownership transfer when "
        "returning file resources."
    )


class UnclosedConnectionRule(
    BaseResourcePerformanceRule
):

    rule_id = UNCLOSED_CONNECTION_RULE_ID

    rule_name = "Potentially unclosed database connection"

    pattern_type = (
        ResourcePatternType.UNCLOSED_CONNECTION
    )

    severity = FindingSeverity.HIGH

    impacts = (
        PerformanceImpact.DATABASE,
        PerformanceImpact.MEMORY,
    )

    rule_description = (
        "A database connection has no recognized "
        "cleanup operation before the end of its scope."
    )

    recommendation = (
        "Ensure connections are explicitly closed "
        "or returned to their connection pool. "
        "Verify the database driver's context "
        "manager semantics."
    )


class UnmanagedHTTPClientRule(
    BaseResourcePerformanceRule
):

    rule_id = UNMANAGED_HTTP_CLIENT_RULE_ID

    rule_name = "Potentially unmanaged HTTP client"

    pattern_type = (
        ResourcePatternType.UNMANAGED_HTTP_CLIENT
    )

    impacts = (
        PerformanceImpact.NETWORK,
        PerformanceImpact.MEMORY,
    )

    rule_description = (
        "An HTTP client or session has no recognized "
        "cleanup operation before the end of its scope."
    )

    recommendation = (
        "Use a supported context manager, close "
        "or aclose operation, or an application "
        "lifecycle handler for shared clients."
    )


class ExcessiveAllocationRule(
    BaseResourcePerformanceRule
):

    rule_id = EXCESSIVE_ALLOCATION_RULE_ID

    rule_name = "Potentially excessive memory allocation"

    pattern_type = (
        ResourcePatternType.EXCESSIVE_ALLOCATION
    )

    finding_type = (
        FindingType.EXCESSIVE_MEMORY_USAGE
    )

    confidence = FindingConfidence.MEDIUM

    dimension_names = (
        "MEMORY",
        "MEMORY_USAGE",
    )

    rule_description = (
        "Collection repetition creates a large "
        "number of element references and may "
        "increase memory consumption."
    )

    recommendation = (
        "Review the required collection size. "
        "Consider lazy iteration, chunking, "
        "or a more compact representation."
    )


class RedundantCollectionCopyRule(
    BaseResourcePerformanceRule
):

    rule_id = REDUNDANT_COPY_RULE_ID

    rule_name = "Redundant collection construction"

    pattern_type = ResourcePatternType.REDUNDANT_COPY

    finding_type = (
        FindingType.REDUNDANT_COLLECTION_COPY
    )

    severity = FindingSeverity.LOW

    dimension_names = (
        "MEMORY",
        "MEMORY_USAGE",
    )

    rule_description = (
        "Nested identical collection constructors "
        "may introduce unnecessary copying or "
        "conversion operations."
    )

    recommendation = (
        "Review whether the outer collection "
        "constructor is necessary. Remove it "
        "when collection semantics are preserved."
    )


class FullFileReadRule(
    BaseResourcePerformanceRule
):

    rule_id = FULL_FILE_READ_RULE_ID

    rule_name = "Potentially unbounded file read"

    pattern_type = ResourcePatternType.FULL_FILE_READ

    finding_type = FindingType.UNBOUNDED_FILE_READ

    dimension_names = (
        "MEMORY",
        "MEMORY_USAGE",
    )

    impacts = (
        PerformanceImpact.MEMORY,
        PerformanceImpact.IO,
    )

    rule_description = (
        "A file read operation has no recognized "
        "explicit size bound. Large files may "
        "consume significant memory."
    )

    recommendation = (
        "Consider bounded reads, line iteration, "
        "or incremental processing when the "
        "maximum file size is not guaranteed."
    )
