from dataclasses import dataclass
from enum import Enum

from app.core.architecture_policy import (
    RESTRICTED_LAYER_DEPENDENCIES,
    LAYER_CONFIDENCE_RANKS,
    MIN_LAYER_VIOLATION_CONFIDENCE,
    EXCLUDED_DEPENDENCY_LAYERS,
)

from app.schemas.architecture import (
    InternalDependencyEdge,
    ModuleLayerClassification,
)

from app.schemas.finding import FindingConfidence


class DependencyEvaluationStatus(str, Enum):
    PERMITTED = "permitted"
    VIOLATION = "violation"
    SKIPPED = "skipped"


@dataclass(frozen=True, slots=True)
class DependencyEvaluation:
    edge: InternalDependencyEdge

    status: DependencyEvaluationStatus

    source: ModuleLayerClassification | None = None
    target: ModuleLayerClassification | None = None

    confidence: FindingConfidence = FindingConfidence.LOW

    reason: str = ""


class LayerDependencyAnalyzer:

    @staticmethod
    def build_classification_index(
        classifications: list[ModuleLayerClassification],
    ) -> dict[str, ModuleLayerClassification]:
        index = {}

        for classification in classifications:
            path = classification.file_path

            if path in index:
                raise ValueError(
                    "Duplicate module classification"
                )

            index[path] = classification

        return index

    @staticmethod
    def get_confidence(
        source: ModuleLayerClassification,
        target: ModuleLayerClassification,
    ) -> FindingConfidence:
        return min(
            (source.confidence, target.confidence),
            key=lambda confidence: (
                LAYER_CONFIDENCE_RANKS[confidence.value]
            ),
        )

    @staticmethod
    def deduplicate_edges(
        edges: list[InternalDependencyEdge],
    ) -> list[InternalDependencyEdge]:
        unique = {}

        for edge in edges:
            key = (
                edge.source_path,
                edge.target_path,
            )

            previous = unique.get(key)

            if (
                previous is None
                or edge.import_line < previous.import_line
            ):
                unique[key] = edge

        return sorted(
            unique.values(),
            key=lambda edge: (
                edge.source_path,
                edge.target_path,
                edge.import_line,
            ),
        )

    def evaluate(
        self,
        edge: InternalDependencyEdge,
        classifications: dict[str, ModuleLayerClassification],
    ) -> DependencyEvaluation:

        source = classifications.get(edge.source_path)
        target = classifications.get(edge.target_path)

        def skipped(reason: str):
            return DependencyEvaluation(
                edge=edge,
                status=DependencyEvaluationStatus.SKIPPED,
                source=source,
                target=target,
                reason=reason,
            )

        if edge.source_path == edge.target_path:
            return skipped("Self dependency")

        if source is None or target is None:
            return skipped("Missing module classification")

        if (
            source.layer.value in EXCLUDED_DEPENDENCY_LAYERS
            or target.layer.value in EXCLUDED_DEPENDENCY_LAYERS
        ):
            return skipped("Excluded or unknown application layer")

        confidence = self.get_confidence(source, target)

        minimum_rank = LAYER_CONFIDENCE_RANKS[
            MIN_LAYER_VIOLATION_CONFIDENCE
        ]

        if LAYER_CONFIDENCE_RANKS[
            confidence.value
        ] < minimum_rank:
            return skipped("Insufficient classification confidence")

        dependency = (
            source.layer.value,
            target.layer.value,
        )

        if dependency in RESTRICTED_LAYER_DEPENDENCIES:
            return DependencyEvaluation(
                edge=edge,
                status=DependencyEvaluationStatus.VIOLATION,
                source=source,
                target=target,
                confidence=confidence,
                reason="Restricted layer dependency",
            )

        return DependencyEvaluation(
            edge=edge,
            status=DependencyEvaluationStatus.PERMITTED,
            source=source,
            target=target,
            confidence=confidence,
            reason="Dependency not restricted by selected policy",
        )