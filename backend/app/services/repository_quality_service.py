import logging

from datetime import datetime, timezone
from time import perf_counter

from app.integrations.github.client import (
    GitHubClient
)

from app.services.repository_context_service import (
    RepositoryContextService
)

from app.analyzers.quality.code_quality_analyzer import (
    CodeQualityAnalyzer
)

from app.schemas.quality_report import (
    RepositoryQualityReport
)

from app.schemas.code_quality import (
    CodeQualityAnalysisResult
)

from app.schemas.intelligence import (
    AnalysisStatus,
    AnalysisWarning
)

from app.schemas.quality_metrics import (
    QualityScoreStatus
)

from app.core.quality_policy import (
    QUALITY_REPORT_VERSION,
    MAX_RULE_WARNINGS
)


logger = logging.getLogger(__name__)

class RepositoryQualityService:

    def __init__(
        self,
        github_client: GitHubClient
    ):

        self.context_service = (
            RepositoryContextService(
                github_client
            )
        )

        self.analyzer = CodeQualityAnalyzer()

    @staticmethod
    def _merge_warnings(
        *warning_groups: list[AnalysisWarning]
    ) -> list[AnalysisWarning]:

        warnings = []

        seen = set()

        truncated = False

        for group in warning_groups:

            for warning in group:

                key = (
                    warning.code,
                    warning.message,
                    warning.file_path
                )

                if key in seen:
                    continue

                seen.add(key)

                if len(warnings) >= MAX_RULE_WARNINGS - 1:

                    truncated = True

                    continue

                warnings.append(warning)

        if truncated:

            warnings.append(
                AnalysisWarning(
                    code="QUALITY_REPORT_WARNINGS_TRUNCATED",

                    message=(
                        "Additional report warnings "
                        "were omitted"
                    )
                )
            )

        return warnings

    @staticmethod
    def _determine_status(
        analysis: CodeQualityAnalysisResult,
        warnings: list[AnalysisWarning],
        *,
        tree_truncated: bool,
        retrieval_incomplete: bool
    ) -> AnalysisStatus:

        if analysis.status == AnalysisStatus.FAILED:

            return AnalysisStatus.FAILED

        if analysis.status == AnalysisStatus.SKIPPED:

            return AnalysisStatus.SKIPPED

        if (
            analysis.status == AnalysisStatus.PARTIAL

            or warnings

            or tree_truncated

            or retrieval_incomplete

            or analysis.findings_truncated
        ):

            return AnalysisStatus.PARTIAL

        if (
            analysis.quality_assessment is not None

            and analysis.quality_assessment.status
            == QualityScoreStatus.PROVISIONAL
        ):

            return AnalysisStatus.PARTIAL

        return AnalysisStatus.SUCCESS

    def _run_analysis(
        self,
        context
    ) -> CodeQualityAnalysisResult:

        try:

            return self.analyzer.analyze(
                context
            )

        except Exception as exc:

            logger.error(
                "Repository quality analysis failed: %s",
                type(exc).__name__
            )

            return CodeQualityAnalysisResult(
                analyzer_name=self.analyzer.name,

                status=AnalysisStatus.FAILED,

                error_message=(
                    "Repository quality analysis failed"
                ),

                warnings=[
                    AnalysisWarning(
                        code="QUALITY_ANALYSIS_FAILED",

                        message=(
                            "The quality analyzer could "
                            "not complete its execution"
                        )
                    )
                ]
            )

    @staticmethod
    def _apply_retrieval_limitations(
        analysis: CodeQualityAnalysisResult,
        *,
        tree_truncated: bool,
        retrieval_incomplete: bool
    ) -> None:

        assessment = analysis.quality_assessment

        if assessment is None:

            return

        if assessment.status == QualityScoreStatus.UNAVAILABLE:

            return

        reasons = list(assessment.reasons)

        if tree_truncated:

            reasons.append(
                "Repository tree was truncated"
            )

        if retrieval_incomplete:

            reasons.append(
                "Repository source retrieval was incomplete"
            )

        if reasons:

            analysis.quality_assessment = (
                assessment.model_copy(
                    update={
                        "status": QualityScoreStatus.PROVISIONAL,

                        "reasons": list(
                            dict.fromkeys(reasons)
                        )
                    }
                )
            )

    def analyze_repository(
        self,
        repository_url: str,
        branch: str | None = None
    ) -> RepositoryQualityReport:

        started_at = perf_counter()

        context_result = (
            self.context_service.build_context(
                repository_url,
                branch
            )
        )

        context = context_result.context

        analysis = self._run_analysis(
            context
        )

        warnings = self._merge_warnings(
            context_result.warnings,

            analysis.warnings
        )

        retrieval = context_result.statistics

        retrieval_incomplete = (
            retrieval.limit_reached

            or retrieval.failed_files > 0

            or retrieval.skipped_files > 0
        )

        self._apply_retrieval_limitations(
            analysis,
            tree_truncated=context.tree.truncated,
            retrieval_incomplete=retrieval_incomplete
        )

        status = self._determine_status(
            analysis,

            warnings,

            tree_truncated=context.tree.truncated,

            retrieval_incomplete=retrieval_incomplete
        )

        duration_ms = round(
            (perf_counter() - started_at) * 1000,
            2
        )

        return RepositoryQualityReport(
            report_version=QUALITY_REPORT_VERSION,

            generated_at=datetime.now(timezone.utc),

            duration_ms=duration_ms,

            status=status,

            snapshot=context.snapshot,

            tree_statistics=context.tree.statistics,

            tree_truncated=context.tree.truncated,

            content_retrieval=retrieval,

            analysis=analysis,

            warnings=warnings
        )

