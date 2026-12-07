from app.core.architecture_policy import (
    LAYER_VIOLATION_RULE_ID,
)

from app.metrics.layer_dependency_analysis import (
    DependencyEvaluation,
    DependencyEvaluationStatus,
)

from app.schemas.architecture import (
    ArchitectureFinding,
    ArchitectureMetadata,
    ApplicationLayer,
)

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingLocation,
    FindingEvidence,
)


class LayerDependencyViolationRule:

    rule_id = LAYER_VIOLATION_RULE_ID
    version = "1.0.0"

    name = "Architectural layer dependency violation"

    @staticmethod
    def get_severity(
        evaluation: DependencyEvaluation,
    ) -> FindingSeverity:
        if evaluation.source is None:
            raise ValueError("Missing source classification")

        if evaluation.source.layer == ApplicationLayer.DOMAIN:
            return FindingSeverity.HIGH

        return FindingSeverity.MEDIUM

    def create_finding(
        self,
        evaluation: DependencyEvaluation,
    ) -> ArchitectureFinding:

        if evaluation.status != DependencyEvaluationStatus.VIOLATION:
            raise ValueError(
                "Cannot create finding for non-violating dependency"
            )

        source = evaluation.source
        target = evaluation.target
        edge = evaluation.edge

        if source is None or target is None:
            raise ValueError("Missing dependency classifications")

        source_layer = source.layer.value
        target_layer = target.layer.value

        return ArchitectureFinding(
            rule_id=self.rule_id,
            rule_version=self.version,
            title=self.name,

            category=FindingCategory.ARCHITECTURE,
            finding_type=FindingType.LAYER_VIOLATION,

            severity=self.get_severity(evaluation),
            confidence=evaluation.confidence,

            description=(
                f"A module classified as {source_layer} "
                f"depends on a module classified as "
                f"{target_layer}. This dependency direction "
                "is restricted by the selected architecture policy."
            ),

            location=FindingLocation(
                file_path=edge.source_path,
                start_line=edge.import_line,
                symbol=edge.target_path,
            ),

            related_locations=[
                FindingLocation(
                    file_path=edge.target_path,
                    start_line=1,
                )
            ],

            evidence=[
                FindingEvidence(
                    description=(
                        f"Restricted dependency direction: "
                        f"{source_layer} -> {target_layer}"
                    )
                )
            ],

            recommendation=(
                "Review the selected architecture policy. "
                "If the dependency is unintended, move the shared "
                "contract into an appropriate inner layer or "
                "introduce dependency inversion. "
                "Verify that the change preserves application behavior."
            ),

            architecture=ArchitectureMetadata(
                source_layer=source.layer,
                target_layer=target.layer,
                source_module=source.module_name,
                target_module=target.module_name,
            ),
        )