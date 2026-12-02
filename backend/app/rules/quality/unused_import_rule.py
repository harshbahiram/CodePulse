from app.rules.base import (
    BaseRule,
    RuleContext,
    RuleMetadata
)

from app.metrics.import_usage import (
    ImportUsageAnalyzer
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


class UnusedImportRule(BaseRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="CQ-008",

            name="Potentially unused import",

            description=(
                "Detects imported names without "
                "identified static usage"
            ),

            category=FindingCategory.CODE_QUALITY,

            finding_type=FindingType.UNUSED_IMPORT,

            default_severity=FindingSeverity.LOW
        )

    def analyze(
        self,
        context: RuleContext
    ) -> list[Finding]:

        result = ImportUsageAnalyzer().analyze(
            context.parsed_file.tree,

            file_path=context.parsed_file.path
        )

        findings = []

        for binding in result.unused_imports:

            findings.append(
                self.create_finding(
                    location=FindingLocation(
                        file_path=(
                            context.parsed_file.path
                        ),

                        start_line=(
                            binding.line_number
                        ),

                        end_line=binding.end_line,

                        start_column=binding.column,

                        end_column=(
                            binding.end_column
                        ),

                        symbol=(
                            binding.binding_name[:500]
                        )
                    ),

                    description=(
                        "No static usage was "
                        "identified for this "
                        "imported binding."
                    ),

                    evidence=[
                        FindingEvidence(
                            description=(
                                "Imported name has "
                                "no identified "
                                "static references"
                            ),

                            metric_name=(
                                "import_usage_count"
                            ),

                            observed_value=0
                        )
                    ],

                    recommendation=(
                        "Verify whether this import "
                        "is required for side effects, "
                        "dynamic access or public "
                        "exports before removing it."
                    ),

                    confidence=(
                        FindingConfidence.MEDIUM
                    )
                )
            )

        return findings