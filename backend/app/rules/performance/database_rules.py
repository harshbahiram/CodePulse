from app.core.performance_policy import (
    N_PLUS_ONE_QUERY_RULE_ID,
    DATABASE_WRITE_LOOP_RULE_ID,
    REPEATED_COMMIT_RULE_ID,
    UNBOUNDED_RETRIEVAL_RULE_ID,
    INDIVIDUAL_INSERT_RULE_ID,
)

from app.metrics.database_performance import (
    DatabasePerformanceAnalyzer,
    DatabasePatternType,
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


class BaseDatabasePerformanceRule(
    BasePerformanceRule
):

    rule_id: str

    rule_name: str

    rule_description: str

    pattern_type: DatabasePatternType

    recommendation: str

    finding_type = (
        FindingType.INEFFICIENT_DATABASE_QUERY
    )

    severity = FindingSeverity.MEDIUM

    confidence = FindingConfidence.LOW

    impacts = (
        PerformanceImpact.DATABASE,
        PerformanceImpact.LATENCY,
    )

    @property
    def dimension(self):
        return PerformanceDimension.DATABASE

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

        patterns = (
            DatabasePerformanceAnalyzer()
            .analyze(parsed_file.tree)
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
                ),

                description=self.rule_description,

                recommendation=self.recommendation,

                confidence=self.confidence,

                impacts=list(self.impacts),

                loop_depth=pattern.loop_depth,

                evidence=[
                    FindingEvidence(
                        description=(
                            "Detected database operation: "
                            + pattern.operation
                        ),
                    ),
                    FindingEvidence(
                        description="Iteration nesting depth",
                        metric_name="loop_depth",
                        observed_value=pattern.loop_depth,
                    ),
                ],
            )

            findings.append(finding)

        return findings


class NPlusOneQueryRule(
    BaseDatabasePerformanceRule
):

    rule_id = N_PLUS_ONE_QUERY_RULE_ID

    rule_name = "Potential N+1 database query"

    pattern_type = DatabasePatternType.N_PLUS_ONE

    finding_type = FindingType.N_PLUS_ONE_QUERY

    severity = FindingSeverity.HIGH

    rule_description = (
        "A database read operation inside iteration "
        "may generate repeated database queries and "
        "additional network round trips. This pattern "
        "may indicate an N+1 query problem."
    )

    recommendation = (
        "Review whether related records can be fetched "
        "using eager loading, joins, prefetching, "
        "or batched queries. Confirm the actual query "
        "count using database instrumentation."
    )


class DatabaseWriteLoopRule(
    BaseDatabasePerformanceRule
):

    rule_id = DATABASE_WRITE_LOOP_RULE_ID

    rule_name = "Database write inside loop"

    pattern_type = (
        DatabasePatternType.WRITE_IN_LOOP
    )

    finding_type = (
        FindingType.DATABASE_WRITE_IN_LOOP
    )

    rule_description = (
        "A database write operation inside iteration "
        "may generate repeated statements, locking "
        "overhead, and database round trips."
    )

    recommendation = (
        "Consider a bulk update, bulk delete, "
        "or batched execution strategy where "
        "application semantics permit."
    )


class RepeatedCommitRule(
    BaseDatabasePerformanceRule
):

    rule_id = REPEATED_COMMIT_RULE_ID

    rule_name = "Repeated transaction commits"

    pattern_type = (
        DatabasePatternType.REPEATED_COMMIT
    )

    finding_type = (
        FindingType.REPEATED_TRANSACTION_COMMIT
    )

    severity = FindingSeverity.HIGH

    confidence = FindingConfidence.MEDIUM

    rule_description = (
        "Committing a transaction inside iteration "
        "may increase transaction management and "
        "database synchronization overhead."
    )

    recommendation = (
        "Consider committing once after a logical "
        "batch of operations. Preserve required "
        "transaction boundaries, rollback behavior, "
        "and partial-failure handling."
    )


class UnboundedRetrievalRule(
    BaseDatabasePerformanceRule
):

    rule_id = UNBOUNDED_RETRIEVAL_RULE_ID

    rule_name = "Potentially unbounded result retrieval"

    pattern_type = (
        DatabasePatternType.UNBOUNDED_RETRIEVAL
    )

    finding_type = (
        FindingType.UNBOUNDED_DATABASE_QUERY
    )

    impacts = (
        PerformanceImpact.DATABASE,
        PerformanceImpact.MEMORY,
        PerformanceImpact.NETWORK,
        PerformanceImpact.LATENCY,
    )

    rule_description = (
        "A database result retrieval operation has "
        "no recognized explicit result-size bound. "
        "Large result sets may increase memory usage "
        "and response latency."
    )

    recommendation = (
        "Consider pagination, bounded queries, "
        "streaming results, or chunked retrieval. "
        "Verify the expected maximum result size."
    )


class IndividualInsertRule(
    BaseDatabasePerformanceRule
):

    rule_id = INDIVIDUAL_INSERT_RULE_ID

    rule_name = "Potentially inefficient individual inserts"

    pattern_type = (
        DatabasePatternType.INDIVIDUAL_INSERT
    )

    finding_type = (
        FindingType.INEFFICIENT_BULK_OPERATION
    )

    rule_description = (
        "Individual insert or persistence operations "
        "inside iteration may be less efficient than "
        "an appropriate bulk persistence strategy. "
        "Some ORMs already batch these operations."
    )

    recommendation = (
        "Evaluate bulk_create, add_all, executemany, "
        "or framework-specific batching. Preserve "
        "validation, ORM events, generated identifiers, "
        "and transaction behavior."
    )