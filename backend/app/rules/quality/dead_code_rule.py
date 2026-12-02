from app.rules.base import (
    BaseRule,
    RuleContext,
    RuleMetadata
)

from app.metrics.reachability import (
    ReachabilityAnalyzer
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


class DeadCodeRule(BaseRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="CQ-009",

            name="Unreachable code block",

            description=(
                "Detects statements following "
                "a terminating control-flow path"
            ),

            category=FindingCategory.CODE_QUALITY,

            finding_type=FindingType.DEAD_CODE,

            default_severity=FindingSeverity.MEDIUM
        )

    def analyze(
        self,
        context: RuleContext
    ) -> list[Finding]:

        result = ReachabilityAnalyzer().analyze(
            context.parsed_file.tree
        )

        findings = []

        for block in result.unreachable_blocks:

            findings.append(
                self.create_finding(
                    location=FindingLocation(
                        file_path=(
                            context.parsed_file.path
                        ),

                        start_line=block.start_line,

                        end_line=block.end_line,

                        start_column=(
                            block.start_column
                        ),

                        end_column=block.end_column
                    ),

                    description=(
                        f"{block.statement_count} "
                        f"statement(s) follow a "
                        f"terminating "
                        f"{block.termination_type} "
                        f"at line "
                        f"{block.termination_line}."
                    ),

                    evidence=[
                        FindingEvidence(
                            description=(
                                "Statements cannot "
                                "be reached through "
                                "the preceding path"
                            ),

                            metric_name=(
                                "unreachable_statements"
                            ),

                            observed_value=(
                                block.statement_count
                            )
                        )
                    ],

                    recommendation=(
                        "Review the intended control "
                        "flow. Remove unreachable "
                        "statements or move required "
                        "logic before the terminating "
                        "statement."
                    ),

                    confidence=FindingConfidence.HIGH
                )
            )

        return findings