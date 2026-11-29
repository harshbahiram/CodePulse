from collections import Counter
from datetime import datetime, timezone
from time import perf_counter

from app.integrations.github.client import (
    GitHubClient
)

from app.services.repository_context_service import (
    RepositoryContextService
)

from app.analyzers.intelligence_orchestrator import (
    IntelligenceOrchestrator
)

from app.core.intelligence_policy import (
    INTELLIGENCE_REPORT_VERSION
)

from app.schemas.intelligence import (
    AnalysisStatus
)

from app.schemas.intelligence_report import (
    IntelligenceSummary,
    RepositoryIntelligenceReport
)


class RepositoryIntelligenceService:

    def __init__(
        self,
        github_client: GitHubClient
    ):

        self.context_service = (
            RepositoryContextService(
                github_client
            )
        )

        self.orchestrator = (
            IntelligenceOrchestrator()
        )

    def _calculate_summary(
        self,
        reports,
        retrieval_warnings
    ) -> IntelligenceSummary:

        results = [
            reports.language,
            reports.framework,
            reports.dependency,
            reports.structure,
            reports.entry_point,
            reports.python_ast,
            reports.python_symbols,
            reports.dependency_graph
        ]

        counts = Counter(
            result.status
            for result in results
        )

        unique_warnings = {
            (
                warning.code,
                warning.message,
                warning.file_path
            )
            for result in results
            for warning in result.warnings
        }

        unique_warnings.update(
            (
                warning.code,
                warning.message,
                warning.file_path
            )
            for warning in retrieval_warnings
        )

        return IntelligenceSummary(
            total_analyzers=len(results),

            successful_analyzers=counts[
                AnalysisStatus.SUCCESS
            ],

            partial_analyzers=counts[
                AnalysisStatus.PARTIAL
            ],

            failed_analyzers=counts[
                AnalysisStatus.FAILED
            ],

            skipped_analyzers=counts[
                AnalysisStatus.SKIPPED
            ],

            total_warnings=len(unique_warnings)
        )

    def _determine_status(
        self,
        summary,
        context_result
    ) -> AnalysisStatus:

        usable_results = (
            summary.successful_analyzers
            + summary.partial_analyzers
        )

        if usable_results == 0:

            return AnalysisStatus.FAILED

        if (
            summary.partial_analyzers
            or summary.failed_analyzers
            or summary.skipped_analyzers
            or context_result.warnings
            or context_result.context.tree.truncated
            or context_result.statistics.skipped_files
            or context_result.statistics.failed_files
        ):

            return AnalysisStatus.PARTIAL

        return AnalysisStatus.SUCCESS

    def analyze_repository(
        self,
        repository_url: str,
        branch: str | None = None
    ) -> RepositoryIntelligenceReport:

        started_at = perf_counter()

        context_result = (
            self.context_service.build_context(
                repository_url,
                branch
            )
        )

        context = context_result.context

        reports = self.orchestrator.analyze(
            context
        )

        summary = self._calculate_summary(
            reports,
            context_result.warnings
        )

        status = self._determine_status(
            summary,
            context_result
        )

        duration_ms = round(
            (perf_counter() - started_at) * 1000,
            2
        )

        return RepositoryIntelligenceReport(
            report_version=INTELLIGENCE_REPORT_VERSION,

            generated_at=datetime.now(timezone.utc),

            duration_ms=duration_ms,

            status=status,

            snapshot=context.snapshot,

            languages=context.languages,

            tree_statistics=context.tree.statistics,

            tree_truncated=context.tree.truncated,

            content_retrieval=(
                context_result.statistics
            ),

            summary=summary,

            analyses=reports,

            warnings=context_result.warnings
        )

