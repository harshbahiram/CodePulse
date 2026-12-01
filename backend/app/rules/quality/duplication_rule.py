from app.rules.base import RuleMetadata

from app.rules.repository_rule import (
    BaseRepositoryRule,
    RepositoryRuleContext,
    RepositoryRuleOutput
)

from app.metrics.duplication import (
    DuplicationDetector
)

from app.schemas.finding import (
    Finding,
    FindingLocation,
    FindingEvidence,
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence
)

from app.core.quality_policy import (
    MIN_DUPLICATE_STATEMENTS,
    MIN_DUPLICATE_BLOCK_LINES
)


class CodeDuplicationRule(BaseRepositoryRule):

    def __init__(
        self,
        minimum_statements=MIN_DUPLICATE_STATEMENTS,
        minimum_lines=MIN_DUPLICATE_BLOCK_LINES
    ):

        self.detector = DuplicationDetector(
            minimum_statements=minimum_statements,
            minimum_lines=minimum_lines
        )

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="CQ-007",

            name="Duplicate code block",

            description=(
                "Detects repeated AST-equivalent "
                "statement sequences"
            ),

            category=FindingCategory.CODE_QUALITY,

            finding_type=FindingType.DUPLICATION,

            default_severity=FindingSeverity.MEDIUM
        )

    @staticmethod
    def _location(occurrence):

        return FindingLocation(
            file_path=occurrence.file_path,

            start_line=occurrence.start_line,

            end_line=occurrence.end_line,

            start_column=occurrence.start_column,

            end_column=occurrence.end_column
        )

    def analyze(
        self,
        context: RepositoryRuleContext
    ) -> RepositoryRuleOutput:

        result = self.detector.detect(
            dict(context.parsed_files)
        )

        findings = []

        for group in result.groups:

            primary = group.occurrences[0]

            related = group.occurrences[1:]

            file_count = len({
                occurrence.file_path
                for occurrence in group.occurrences
            })

            findings.append(
                Finding(
                    rule_id=self.metadata.rule_id,

                    rule_version=self.metadata.version,

                    title=self.metadata.name,

                    description=(
                        f"A matching sequence of "
                        f"{group.statement_count} "
                        f"statements occurs "
                        f"{len(group.occurrences)} "
                        f"times across {file_count} "
                        f"file(s)."
                    ),

                    category=(
                        FindingCategory.CODE_QUALITY
                    ),

                    finding_type=(
                        FindingType.DUPLICATION
                    ),

                    severity=FindingSeverity.MEDIUM,

                    confidence=FindingConfidence.HIGH,

                    location=self._location(primary),

                    related_locations=[
                        self._location(occurrence)
                        for occurrence in related
                    ],

                    evidence=[
                        FindingEvidence(
                            description=(
                                "Matching statement "
                                "sequence detected"
                            ),

                            metric_name=(
                                "duplicate_statements"
                            ),

                            observed_value=(
                                group.statement_count
                            ),

                            threshold_value=(
                                self.detector
                                .minimum_statements
                            )
                        ),

                        FindingEvidence(
                            description=(
                                "Number of matching "
                                "code locations"
                            ),

                            metric_name=(
                                "duplicate_occurrences"
                            ),

                            observed_value=len(
                                group.occurrences
                            )
                        )
                    ],

                    recommendation=(
                        "Review the matching code "
                        "locations and consider "
                        "extracting genuinely shared "
                        "logic into a reusable function "
                        "or component."
                    )
                )
            )

        return RepositoryRuleOutput(
            findings=findings,

            truncated=result.metrics.truncated
        )