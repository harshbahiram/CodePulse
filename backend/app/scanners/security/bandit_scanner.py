from collections import Counter
from pathlib import PurePosixPath
from time import perf_counter

from app.core.security_policy import (
    BANDIT_SUPPORTED_EXTENSIONS,
    MAX_BANDIT_FILES,
    MAX_BANDIT_FILE_BYTES,
    MAX_BANDIT_TOTAL_BYTES,
    MAX_BANDIT_FINDINGS,
    MAX_BANDIT_FINDINGS_PER_FILE,
    MAX_BANDIT_WARNINGS
)

from app.integrations.bandit.runner import BanditRunner

from app.integrations.bandit.normalizer import (
    BanditFindingNormalizer
)

from app.integrations.bandit.exceptions import (
    BanditError
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus,
    AnalysisWarning
)

from app.schemas.bandit_scan import (
    BanditScanResult,
    BanditScanStatistics
)

class BanditScanner:

    def __init__(
        self,
        runner: BanditRunner | None = None
    ):

        self.runner = (
            runner if runner is not None
            else BanditRunner()
        )

        self.normalizer = BanditFindingNormalizer()

    @property
    def name(self):

        return "bandit_scanner"

    @staticmethod
    def is_supported_file(path):

        return (
            PurePosixPath(path).suffix.lower()
            in BANDIT_SUPPORTED_EXTENSIONS
        )

    def _select_sources(self, context):

        candidates = sorted({

            entry.path

            for entry in context.tree.entries

            if entry.is_file

            and self.is_supported_file(entry.path)
        })

        sources = {}

        total_bytes = 0

        limit_reached = False

        for path in candidates:

            file = context.file_contents.get(path)

            if file is None:

                continue

            source = file.content

            size = len(source.encode("utf-8"))

            if size > MAX_BANDIT_FILE_BYTES:

                limit_reached = True

                continue

            if len(sources) >= MAX_BANDIT_FILES:

                limit_reached = True

                break

            if total_bytes + size > (
                MAX_BANDIT_TOTAL_BYTES
            ):

                limit_reached = True

                continue

            sources[path] = source

            total_bytes += size

        return (
            candidates,
            sources,
            total_bytes,
            limit_reached
        )

    def _collect_findings(
        self,
        execution,
        failed_paths
    ):

        findings = []

        fingerprints = set()

        file_counts = Counter()

        truncated = False

        invalid_count = 0

        for issue in execution.payload["results"]:

            try:

                finding = self.normalizer.normalize(
                    issue,
                    execution.file_mapping
                )

            except ValueError:

                finding = None

            if finding is None:

                invalid_count += 1

                continue

            path = finding.location.file_path

            if path in failed_paths:

                invalid_count += 1

                continue

            if finding.fingerprint in fingerprints:

                continue

            if file_counts[path] >= (
                MAX_BANDIT_FINDINGS_PER_FILE
            ):

                truncated = True

                continue

            if len(findings) >= MAX_BANDIT_FINDINGS:

                truncated = True

                break

            fingerprints.add(
                finding.fingerprint
            )

            file_counts[path] += 1

            findings.append(finding)

        severity_order = {
            "critical": 0,
            "high": 1,
            "medium": 2,
            "low": 3,
            "info": 4
        }

        findings.sort(
            key=lambda finding: (
                severity_order[finding.severity.value],

                finding.location.file_path,

                finding.location.start_line,

                finding.rule_id,

                finding.fingerprint
            )
        )

        return findings, truncated, invalid_count

    def analyze(
        self,
        context: RepositoryContext
    ) -> BanditScanResult:

        started = perf_counter()

        (
            candidates,
            sources,
            total_bytes,
            limit_reached
        ) = self._select_sources(context)

        skipped = len(candidates) - len(sources)

        warnings = []

        def duration():

            return (
                perf_counter() - started
            ) * 1000

        if not sources:

            return BanditScanResult(
                analyzer_name=self.name,

                status=AnalysisStatus.SKIPPED,

                statistics=BanditScanStatistics(
                    total_candidate_files=len(
                        candidates
                    ),

                    skipped_files=skipped
                ),

                tree_truncated=context.tree.truncated,

                scan_limit_reached=limit_reached,

                duration_ms=duration()
            )

        try:

            execution = self.runner.run(sources)

        except BanditError as error:

            return BanditScanResult(
                analyzer_name=self.name,

                status=AnalysisStatus.FAILED,

                error_message="Bandit scan failed",

                warnings=[
                    AnalysisWarning(
                        code=error.code,

                        message="Bandit execution did not complete"
                    )
                ],

                statistics=BanditScanStatistics(
                    total_candidate_files=len(
                        candidates
                    ),

                    submitted_files=len(sources),

                    skipped_files=skipped,

                    failed_files=len(sources)
                ),

                tree_truncated=context.tree.truncated,

                scan_limit_reached=limit_reached,

                duration_ms=duration()
            )

        failed_paths = set()

        unknown_errors = False

        for error in execution.payload["errors"]:

            if not isinstance(error, dict):

                unknown_errors = True

                continue

            path = self.normalizer.resolve_path(
                error.get("filename"),

                execution.file_mapping
            )

            if path is None:

                unknown_errors = True

                continue

            failed_paths.add(path)

        for path in sorted(failed_paths):

            if len(warnings) >= (
                MAX_BANDIT_WARNINGS - 5
            ):

                break

            warnings.append(
                AnalysisWarning(
                    code="BANDIT_FILE_FAILED",

                    message="Bandit could not analyze this file",

                    file_path=path
                )
            )

        if unknown_errors:

            warnings.append(
                AnalysisWarning(
                    code="BANDIT_UNKNOWN_FILE_ERROR",

                    message="Bandit reported an unmapped error"
                )
            )

        if skipped:

            warnings.append(
                AnalysisWarning(
                    code="BANDIT_FILES_SKIPPED",

                    message="Some Python files were not submitted"
                )
            )

        findings, truncated, invalid_count = (
            self._collect_findings(
                execution,
                failed_paths
            )
        )

        if invalid_count:

            warnings.append(
                AnalysisWarning(
                    code="BANDIT_INVALID_FINDINGS",

                    message="Some Bandit findings were rejected"
                )
            )

        if truncated:

            warnings.append(
                AnalysisWarning(
                    code="BANDIT_FINDINGS_TRUNCATED",

                    message="Bandit finding limit reached"
                )
            )

        scanned = len(sources) - len(failed_paths)

        status = AnalysisStatus.SUCCESS

        error_message = None

        if scanned == 0:

            status = AnalysisStatus.FAILED

            error_message = (
                "Bandit could not analyze submitted files"
            )

        elif (
            warnings
            or limit_reached
            or context.tree.truncated
        ):

            status = AnalysisStatus.PARTIAL

        return BanditScanResult(

            analyzer_name=self.name,

            status=status,

            error_message=error_message,

            warnings=warnings,

            findings=findings,

            statistics=BanditScanStatistics(
                total_candidate_files=len(candidates),

                submitted_files=len(sources),

                scanned_files=scanned,

                skipped_files=skipped,

                failed_files=len(failed_paths),

                scanned_bytes=sum(
                    len(source.encode("utf-8"))

                    for path, source in sources.items()

                    if path not in failed_paths
                ),

                total_findings=len(findings),

                affected_files=len({
                    finding.location.file_path

                    for finding in findings
                })
            ),

            tree_truncated=context.tree.truncated,

            scan_limit_reached=limit_reached,

            findings_truncated=(
                truncated or invalid_count > 0
            ),

            duration_ms=duration()
        )

