from datetime import datetime, timezone
from time import perf_counter

from app.services.repository_context_service import (
    RepositoryContextService,
)

from app.analyzers.security.orchestrator import (
    SecurityAnalysisOrchestrator,
)

from app.core.security_policy import (
    SECURITY_REPORT_VERSION,
    MAX_SECURITY_WARNINGS,
)

from app.schemas.intelligence import AnalysisWarning

from app.schemas.security_report import (
    RepositorySecurityReport,
)


class RepositorySecurityService:

    def __init__(
        self,
        github_client,
        *,
        context_service=None,
        orchestrator=None,
    ):

        self.context_service = (
            context_service
            if context_service is not None
            else RepositoryContextService(github_client)
        )

        self.orchestrator = (
            orchestrator
            if orchestrator is not None
            else SecurityAnalysisOrchestrator()
        )

    @staticmethod
    def _merge_warnings(*warning_groups):

        warnings = []
        seen = set()

        for group in warning_groups:

            for warning in group:

                key = (
                    warning.code,
                    warning.message,
                    warning.file_path,
                )

                if key in seen:
                    continue

                seen.add(key)
                warnings.append(warning)

        if len(warnings) > MAX_SECURITY_WARNINGS:

            warnings = warnings[
                :MAX_SECURITY_WARNINGS - 1
            ]

            warnings.append(
                AnalysisWarning(
                    code="SECURITY_REPORT_WARNINGS_TRUNCATED",
                    message="Some report warnings were omitted",
                )
            )

        return warnings

    def analyze_repository(
        self,
        repository_url,
        branch=None,
    ) -> RepositorySecurityReport:

        started = perf_counter()

        context_result = (
            self.context_service.build_context(
                repository_url=repository_url,
                branch=branch,
            )
        )

        context = context_result.context

        retrieval = context_result.statistics

        retrieval_incomplete = bool(
            retrieval.failed_files
            or retrieval.skipped_files
            or retrieval.limit_reached
            or retrieval.downloaded_files
            < retrieval.eligible_files
        )

        pipeline = self.orchestrator.analyze(
            context,
            retrieval_incomplete=retrieval_incomplete,
        )

        warnings = self._merge_warnings(
            context_result.warnings,
            pipeline.warnings,
        )

        return RepositorySecurityReport(
            report_version=SECURITY_REPORT_VERSION,
            generated_at=datetime.now(timezone.utc),
            duration_ms=round(
                (perf_counter() - started) * 1000,
                2,
            ),
            status=pipeline.status,
            snapshot=context.snapshot,
            tree_statistics=context.tree.statistics,
            tree_truncated=context.tree.truncated,
            content_retrieval=retrieval,
            assessment=pipeline.assessment,
            findings=pipeline.findings,
            finding_groups=pipeline.finding_groups,
            dependency_vulnerabilities=(
                pipeline.dependency_vulnerabilities
            ),
            scanners=pipeline.scanners,
            warnings=warnings,
            findings_truncated=pipeline.findings_truncated,
        )