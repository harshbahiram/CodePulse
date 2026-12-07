from collections import Counter
from time import perf_counter

from app.analyzers.base import BaseAnalyzer

from app.analyzers.python_ast_analyzer import PythonASTAnalyzer

from app.core.architecture_policy import (
    MAX_ARCHITECTURE_ANALYZED_FILES,
    MAX_ARCHITECTURE_TOTAL_BYTES,
    MAX_ARCHITECTURE_WARNINGS,
)

from app.metrics.layer_discovery import LayerDiscoveryEngine

from app.schemas.architecture import (
    ApplicationLayer,
    LayerDiscoveryResult,
    LayerDiscoveryStatistics,
    ModuleLayerClassification,
)

from app.schemas.finding import FindingConfidence

from app.schemas.intelligence import (
    AnalysisStatus,
    AnalysisWarning,
    RepositoryContext,
)


class ApplicationLayerAnalyzer(
    BaseAnalyzer[LayerDiscoveryResult]
):

    def __init__(self):
        self.ast_analyzer = PythonASTAnalyzer()
        self.discovery_engine = LayerDiscoveryEngine()

    @property
    def name(self) -> str:
        return "application_layer_analyzer"

    @staticmethod
    def build_statistics(
        classifications: list[ModuleLayerClassification],
        total_candidates: int,
        skipped_files: int,
        failed_files: int,
    ) -> LayerDiscoveryStatistics:
        distribution = Counter(
            item.layer for item in classifications
        )

        confidence_counts = Counter(
            item.confidence for item in classifications
        )

        unknown = distribution.get(
            ApplicationLayer.UNKNOWN, 0
        )

        return LayerDiscoveryStatistics(
            total_candidate_files=total_candidates,
            analyzed_files=len(classifications),
            skipped_files=skipped_files,
            failed_files=failed_files,
            classified_modules=len(classifications) - unknown,
            unknown_modules=unknown,
            high_confidence_modules=confidence_counts.get(
                FindingConfidence.HIGH, 0
            ),
            medium_confidence_modules=confidence_counts.get(
                FindingConfidence.MEDIUM, 0
            ),
            low_confidence_modules=confidence_counts.get(
                FindingConfidence.LOW, 0
            ),
            layer_distribution=dict(distribution),
        )

    def analyze_parsed(
        self,
        ast_report,
        parsed_files,
    ) -> LayerDiscoveryResult:
        started = perf_counter()

        classifications = []
        warnings = list(
            ast_report.warnings[:MAX_ARCHITECTURE_WARNINGS]
        )

        total_candidates = (
            ast_report.statistics.total_python_files
        )

        skipped_files = ast_report.statistics.skipped_files
        failed_files = ast_report.statistics.failed_files

        limit_reached = ast_report.parsing_limit_reached

        analyzed_bytes = 0

        def add_warning(code, message, file_path=None):
            if len(warnings) < MAX_ARCHITECTURE_WARNINGS:
                warnings.append(
                    AnalysisWarning(
                        code=code,
                        message=message,
                        file_path=file_path,
                    )
                )

        for path, parsed in sorted(parsed_files.items()):
            source_bytes = parsed.metrics.source_bytes

            if (
                len(classifications) >= MAX_ARCHITECTURE_ANALYZED_FILES
                or analyzed_bytes + source_bytes
                > MAX_ARCHITECTURE_TOTAL_BYTES
            ):
                skipped_files += 1
                limit_reached = True
                continue

            analyzed_bytes += source_bytes

            try:
                classification = self.discovery_engine.discover(
                    path,
                    parsed.tree,
                )

                classifications.append(classification)

            except Exception:
                failed_files += 1

                add_warning(
                    "LAYER_CLASSIFICATION_FAILED",
                    "Unable to classify Python module",
                    path,
                )

        if limit_reached:
            add_warning(
                "LAYER_ANALYSIS_LIMIT",
                "Application layer analysis reached resource limits",
            )

        statistics = self.build_statistics(
            classifications=classifications,
            total_candidates=total_candidates,
            skipped_files=skipped_files,
            failed_files=failed_files,
        )

        error_message = None

        if not classifications:
            if failed_files or ast_report.status == AnalysisStatus.FAILED:
                status = AnalysisStatus.FAILED
                error_message = "Application layer analysis failed"
            else:
                status = AnalysisStatus.SKIPPED

        elif (
            skipped_files
            or failed_files
            or limit_reached
            or ast_report.tree_truncated
            or ast_report.status != AnalysisStatus.SUCCESS
        ):
            status = AnalysisStatus.PARTIAL

        else:
            status = AnalysisStatus.SUCCESS

        return LayerDiscoveryResult(
            analyzer_name=self.name,
            status=status,
            error_message=error_message,
            classifications=classifications,
            statistics=statistics,
            warnings=warnings,
            tree_truncated=ast_report.tree_truncated,
            analysis_limit_reached=limit_reached,
            duration_ms=round(
                (perf_counter() - started) * 1000,
                2,
            ),
        )

    def analyze(
        self,
        context: RepositoryContext,
    ) -> LayerDiscoveryResult:
        ast_report, parsed_files = (
            self.ast_analyzer.analyze_with_trees(context)
        )

        return self.analyze_parsed(
            ast_report,
            parsed_files,
        )