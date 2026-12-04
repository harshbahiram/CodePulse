import ast
from collections import defaultdict
from dataclasses import dataclass
from pathlib import PurePosixPath

from app.core.architecture_policy import (
    LAYER_DIRECTORY_HINTS,
    LAYER_FILENAME_SUFFIXES,
    LAYER_FILENAME_HINTS,
    LAYER_IMPORT_HINTS,
    LAYER_CLASS_SUFFIXES,
    LAYER_DIRECTORY_WEIGHT,
    LAYER_FILENAME_WEIGHT,
    LAYER_IMPORT_WEIGHT,
    LAYER_CLASS_WEIGHT,
    LAYER_DECORATOR_WEIGHT,
    LAYER_MINIMUM_SCORE,
    LAYER_HIGH_CONFIDENCE_SCORE,
    LAYER_MINIMUM_SCORE_MARGIN,
    MAX_LAYER_EVIDENCE,
    HTTP_ROUTE_DECORATORS,
    ROUTE_RECEIVER_HINTS,
)

from app.schemas.architecture import (
    ApplicationLayer,
    LayerDetectionEvidence,
    ModuleLayerClassification,
)

from app.schemas.finding import FindingConfidence


@dataclass(frozen=True, slots=True)
class LayerSignal:
    layer: ApplicationLayer
    strategy: str
    weight: int
    description: str


class ModuleNameResolver:

    @staticmethod
    def resolve(file_path: str) -> str:
        path = PurePosixPath(file_path.replace("\\", "/"))

        parts = list(path.with_suffix("").parts)

        if parts and parts[-1] == "__init__":
            parts.pop()

        return ".".join(parts) or "__root__"


class DirectoryLayerDetector:

    def detect(self, file_path: str) -> list[LayerSignal]:
        path = PurePosixPath(file_path.replace("\\", "/"))

        directories = [
            part.lower()
            for part in path.parts[:-1]
        ]

        # Prefer the nearest recognized directory.
        for directory in reversed(directories):
            matches = []

            for layer, hints in LAYER_DIRECTORY_HINTS.items():
                if directory in hints:
                    matches.append(
                        LayerSignal(
                            layer=ApplicationLayer(layer),
                            strategy="directory",
                            weight=LAYER_DIRECTORY_WEIGHT,
                            description=(
                                f"Recognized layer directory: {directory}"
                            ),
                        )
                    )

            if matches:
                return matches

        return []


class FilenameLayerDetector:

    def detect(self, file_path: str) -> list[LayerSignal]:
        stem = PurePosixPath(
            file_path.replace("\\", "/")
        ).stem.lower()

        if (
            stem.startswith("test_")
            or stem.endswith("_test")
            or stem == "conftest"
        ):
            return [
                LayerSignal(
                    layer=ApplicationLayer.TEST,
                    strategy="filename",
                    weight=LAYER_FILENAME_WEIGHT,
                    description="Recognized test filename",
                )
            ]

        signals = []

        for layer, suffixes in LAYER_FILENAME_SUFFIXES.items():
            if stem.endswith(suffixes):
                signals.append(
                    LayerSignal(
                        layer=ApplicationLayer(layer),
                        strategy="filename",
                        weight=LAYER_FILENAME_WEIGHT,
                        description="Recognized layer filename suffix",
                    )
                )

        for layer, names in LAYER_FILENAME_HINTS.items():
            if stem in names:
                signals.append(
                    LayerSignal(
                        layer=ApplicationLayer(layer),
                        strategy="filename",
                        weight=LAYER_FILENAME_WEIGHT,
                        description="Recognized layer filename",
                    )
                )

        return signals


class ImportLayerDetector:

    @staticmethod
    def extract_imports(tree: ast.Module) -> set[str]:
        imports = set()

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(
                    alias.name for alias in node.names
                )

            elif isinstance(node, ast.ImportFrom):
                if node.level == 0 and node.module:
                    imports.add(node.module)

        return imports

    def detect(self, tree: ast.Module) -> list[LayerSignal]:
        imports = self.extract_imports(tree)
        signals = []

        for layer, hints in LAYER_IMPORT_HINTS.items():
            matches = sorted({
                hint
                for hint in hints
                for imported in imports
                if (
                    imported == hint
                    or imported.startswith(hint + ".")
                )
            })

            if matches:
                signals.append(
                    LayerSignal(
                        layer=ApplicationLayer(layer),
                        strategy="import",
                        weight=LAYER_IMPORT_WEIGHT,
                        description=(
                            "Recognized framework imports: "
                            + ", ".join(matches)
                        ),
                    )
                )

        return signals


class ClassLayerDetector:

    def detect(self, tree: ast.Module) -> list[LayerSignal]:
        signals = []

        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue

            for layer, suffixes in LAYER_CLASS_SUFFIXES.items():
                if node.name.endswith(suffixes):
                    signals.append(
                        LayerSignal(
                            layer=ApplicationLayer(layer),
                            strategy="class",
                            weight=LAYER_CLASS_WEIGHT,
                            description=(
                                "Class naming convention matches layer"
                            ),
                        )
                    )

        return signals


class DecoratorLayerDetector:

    def detect(self, tree: ast.Module) -> list[LayerSignal]:
        imports = ImportLayerDetector.extract_imports(tree)

        supported_framework = any(
            imported == framework
            or imported.startswith(framework + ".")
            for imported in imports
            for framework in ("fastapi", "flask", "starlette")
        )

        if not supported_framework:
            return []

        for node in ast.walk(tree):
            if not isinstance(
                node, (ast.FunctionDef, ast.AsyncFunctionDef)
            ):
                continue

            for decorator in node.decorator_list:
                expression = (
                    decorator.func
                    if isinstance(decorator, ast.Call)
                    else decorator
                )

                if not isinstance(expression, ast.Attribute):
                    continue

                if expression.attr not in HTTP_ROUTE_DECORATORS:
                    continue

                receiver = expression.value

                if not isinstance(receiver, ast.Name):
                    continue

                if receiver.id not in ROUTE_RECEIVER_HINTS:
                    continue

                return [
                    LayerSignal(
                        layer=ApplicationLayer.PRESENTATION,
                        strategy="decorator",
                        weight=LAYER_DECORATOR_WEIGHT,
                        description="Potential HTTP route decorator",
                    )
                ]

        return []


class LayerDiscoveryEngine:

    def __init__(self):
        self.directory_detector = DirectoryLayerDetector()
        self.filename_detector = FilenameLayerDetector()
        self.import_detector = ImportLayerDetector()
        self.class_detector = ClassLayerDetector()
        self.decorator_detector = DecoratorLayerDetector()

    @staticmethod
    def deduplicate_signals(
        signals: list[LayerSignal],
    ) -> list[LayerSignal]:
        unique = {}

        for signal in signals:
            key = (signal.layer, signal.strategy)

            previous = unique.get(key)

            if previous is None or signal.weight > previous.weight:
                unique[key] = signal

        return sorted(
            unique.values(),
            key=lambda item: (
                item.layer.value,
                item.strategy,
            ),
        )

    @staticmethod
    def calculate_scores(
        signals: list[LayerSignal],
    ) -> dict[ApplicationLayer, int]:
        scores = defaultdict(int)

        for signal in signals:
            scores[signal.layer] += signal.weight

        return dict(scores)

    @staticmethod
    def select_layer(
        scores: dict[ApplicationLayer, int],
    ) -> tuple[ApplicationLayer, FindingConfidence]:
        if not scores:
            return ApplicationLayer.UNKNOWN, FindingConfidence.LOW

        ranked = sorted(
            scores.items(),
            key=lambda item: (-item[1], item[0].value),
        )

        layer, score = ranked[0]

        second_score = ranked[1][1] if len(ranked) > 1 else 0

        margin = score - second_score

        if score < LAYER_MINIMUM_SCORE:
            return ApplicationLayer.UNKNOWN, FindingConfidence.LOW

        if margin < LAYER_MINIMUM_SCORE_MARGIN:
            return ApplicationLayer.UNKNOWN, FindingConfidence.LOW

        if score >= LAYER_HIGH_CONFIDENCE_SCORE:
            return layer, FindingConfidence.HIGH

        return layer, FindingConfidence.MEDIUM

    def discover(
        self,
        file_path: str,
        tree: ast.Module,
    ) -> ModuleLayerClassification:
        if not isinstance(tree, ast.Module):
            raise TypeError("Expected Python AST module")

        if not isinstance(file_path, str) or not file_path.strip():
            raise ValueError("Invalid file path")

        signals = [
            *self.directory_detector.detect(file_path),
            *self.filename_detector.detect(file_path),
            *self.import_detector.detect(tree),
            *self.class_detector.detect(tree),
            *self.decorator_detector.detect(tree),
        ]

        signals = self.deduplicate_signals(signals)
        scores = self.calculate_scores(signals)

        # Explicit test filenames and test directories
        # take precedence over production-layer hints.
        path_parts = PurePosixPath(
            file_path.replace("\\", "/")
        ).parts[:-1]

        in_test_directory = any(
            part.lower() in LAYER_DIRECTORY_HINTS["test"]
            for part in path_parts
        )

        test_signals = [
            signal for signal in signals
            if signal.layer == ApplicationLayer.TEST
            and signal.strategy in {"directory", "filename"}
        ]

        if in_test_directory or test_signals:
            layer = ApplicationLayer.TEST
            confidence = FindingConfidence.HIGH

            evidence = [
                LayerDetectionEvidence(
                    strategy="test_override",
                    description="Explicit test path or filename",
                )
            ]

        else:
            layer, confidence = self.select_layer(scores)

            evidence = [
                LayerDetectionEvidence(
                    strategy=signal.strategy,
                    description=(
                        f"{signal.layer.value}: "
                        f"{signal.description}"
                    ),
                )
                for signal in signals[:MAX_LAYER_EVIDENCE]
            ]

        return ModuleLayerClassification(
            module_name=ModuleNameResolver.resolve(file_path),
            file_path=file_path,
            layer=layer,
            confidence=confidence,
            evidence=evidence,
        )