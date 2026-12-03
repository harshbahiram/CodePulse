from app.schemas.intelligence import AnalysisStatus

from app.schemas.security import SecurityScannerType

from app.schemas.security_assessment import ScannerCoverage


class SecurityCoverageBuilder:

    @staticmethod
    def _build(
        *,
        scanner,
        result,
        total,
        analyzed,
        skipped,
        failed,
        discovery_complete=True,
    ):

        truncated = bool(
            getattr(result, "findings_truncated", False)
        )

        incomplete = bool(
            getattr(result, "tree_truncated", False)
            or getattr(result, "scan_limit_reached", False)
            or not discovery_complete
        )

        applicable = not (
            total == 0
            and result.status == AnalysisStatus.SKIPPED
            and not result.warnings
            and not incomplete
            and not truncated
        )

        status = result.status

        if (
            status == AnalysisStatus.SUCCESS
            and (
                skipped
                or failed
                or truncated
                or incomplete
            )
        ):
            status = AnalysisStatus.PARTIAL

        return ScannerCoverage(
            scanner=scanner,
            status=status,
            applicable=applicable,
            total_items=total,
            analyzed_items=analyzed,
            skipped_items=skipped,
            failed_items=failed,
            findings_truncated=truncated,
            coverage_incomplete=incomplete,
        )

    def custom_ast(
        self,
        result,
        discovery_complete=True,
    ):

        stats = result.statistics

        return self._build(
            scanner=SecurityScannerType.CUSTOM_AST,
            result=result,
            total=stats.total_candidate_files,
            analyzed=stats.analyzed_files,
            skipped=stats.skipped_files,
            failed=stats.failed_files,
            discovery_complete=discovery_complete,
        )

    def secrets(
        self,
        result,
        discovery_complete=True,
    ):

        stats = result.statistics

        return self._build(
            scanner=SecurityScannerType.SECRET_SCANNER,
            result=result,
            total=stats.total_candidate_files,
            analyzed=stats.scanned_files,
            skipped=stats.skipped_files,
            failed=stats.failed_files,
            discovery_complete=discovery_complete,
        )

    def bandit(
        self,
        result,
        discovery_complete=True,
    ):

        stats = result.statistics

        return self._build(
            scanner=SecurityScannerType.BANDIT,
            result=result,
            total=stats.total_candidate_files,
            analyzed=stats.scanned_files,
            skipped=stats.skipped_files,
            failed=stats.failed_files,
            discovery_complete=discovery_complete,
        )

    def dependencies(
        self,
        result,
        discovery_complete=True,
    ):

        stats = result.statistics

        return self._build(
            scanner=SecurityScannerType.OSV,
            result=result,
            total=stats.total_dependencies,
            analyzed=stats.scanned_dependencies,
            skipped=stats.skipped_dependencies,
            failed=stats.failed_dependencies,
            discovery_complete=discovery_complete,
        )

    @staticmethod
    def unavailable(scanner):

        return ScannerCoverage(
            scanner=scanner,
            status=AnalysisStatus.FAILED,
            applicable=True,
            coverage_incomplete=True,
        )