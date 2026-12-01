import logging

from dataclasses import dataclass
from time import perf_counter

from app.rules.base import RuleContext

from app.rules.registry import RuleRegistry

from app.schemas.rule_config import (
    RuleConfiguration
)

from app.parsers.python_parser import (
    ParsedPythonFile
)

from app.schemas.finding import Finding

from app.schemas.intelligence import (
    AnalysisWarning
)

from app.schemas.code_quality import (
    RuleExecutionResult,
    RuleExecutionStatus
)

from app.analyzers.quality.finding_collector import (
    FindingCollector,
    CollectionStatus
)

from app.core.quality_policy import (
    MAX_RULE_WARNINGS
)

from types import MappingProxyType

from app.rules.repository_rule import (
    BaseRepositoryRule,
    RepositoryRuleContext,
    RepositoryRuleOutput
)


logger = logging.getLogger(__name__)


@dataclass
class RuleEngineResult:

    findings: list[Finding]

    rule_results: list[RuleExecutionResult]

    warnings: list[AnalysisWarning]

    findings_truncated: bool

    warnings_truncated: bool

    analyzed_paths: set[str]

class RuleEngine:

    def __init__(
        self,
        registry: RuleRegistry,
        configuration: RuleConfiguration | None = None
    ):

        self.registry = registry

        self.configuration = (
            configuration
            or RuleConfiguration()
        )

    def _execute_repository_rule(
        self,
        rule,
        parsed_files,
        collector
    ):

        started_at = perf_counter()

        metadata = rule.metadata

        warnings = []

        accepted_findings = 0

        findings_truncated = False

        analyzed_paths = set()

        failed_files = 0

        status = RuleExecutionStatus.SKIPPED

        if parsed_files:

            try:

                context = RepositoryRuleContext(
                    parsed_files=MappingProxyType(
                        parsed_files
                    )
                )

                output = rule.analyze(context)

                if not isinstance(
                    output,
                    RepositoryRuleOutput
                ):

                    raise TypeError(
                        "Invalid repository rule output"
                    )

                if not isinstance(
                    output.findings,
                    list
                ):

                    raise TypeError(
                        "Expected a finding list"
                    )

                for finding in output.findings:

                    if not isinstance(
                        finding,
                        Finding
                    ):

                        raise TypeError(
                            "Invalid finding type"
                        )

                    if (
                        finding.rule_id
                        != metadata.rule_id
                    ):

                        raise ValueError(
                            "Finding rule ID mismatch"
                        )

                    locations = [
                        finding.location,
                        *finding.related_locations
                    ]

                    for location in locations:

                        if (
                            location.file_path
                            not in parsed_files
                        ):

                            raise ValueError(
                                "Unknown finding location"
                            )

                findings_truncated = (
                    output.truncated
                )

                for finding in output.findings:

                    collection_status = (
                        collector.add(finding)
                    )

                    if (
                        collection_status
                        == CollectionStatus.ACCEPTED
                    ):

                        accepted_findings += 1

                    elif (
                        collection_status
                        == CollectionStatus.LIMIT_REACHED
                    ):

                        findings_truncated = True

                analyzed_paths.update(
                    parsed_files.keys()
                )

                status = (
                    RuleExecutionStatus.PARTIAL
                    if findings_truncated
                    else RuleExecutionStatus.SUCCESS
                )

            except Exception as exc:

                logger.error(
                    "Repository rule %s failed: %s",
                    metadata.rule_id,
                    type(exc).__name__
                )

                status = RuleExecutionStatus.FAILED

                failed_files = len(parsed_files)

                warnings.append(
                    AnalysisWarning(
                        code="REPOSITORY_RULE_FAILED",

                        message=(
                            f"Repository rule "
                            f"{metadata.rule_id} failed"
                        )
                    )
                )

        duration_ms = round(
            (perf_counter() - started_at) * 1000,
            2
        )

        result = RuleExecutionResult(
            rule_id=metadata.rule_id,

            rule_name=metadata.name,

            status=status,

            analyzed_files=len(analyzed_paths),

            failed_files=failed_files,

            total_findings=accepted_findings,

            duration_ms=duration_ms,

            findings_truncated=findings_truncated,

            error_message=(
                "Repository rule execution failed"
                if status == RuleExecutionStatus.FAILED
                else None
            )
        )

        return result, warnings, analyzed_paths

    def execute(
        self,
        parsed_files: dict[str, ParsedPythonFile]
    ) -> RuleEngineResult:

        collector = FindingCollector()

        rule_results = []

        warnings = []

        warnings_truncated = False

        analyzed_paths = set()

        repository_findings_truncated = False

        enabled_ids = {
            rule.metadata.rule_id
            for rule in self.registry.get_enabled_rules(
                self.configuration
            )
        }

        for rule in self.registry.get_all_rules():

            metadata = rule.metadata

            if metadata.rule_id not in enabled_ids:

                rule_results.append(
                    RuleExecutionResult(
                        rule_id=metadata.rule_id,
                        rule_name=metadata.name,
                        status=RuleExecutionStatus.SKIPPED,
                        analyzed_files=0,
                        failed_files=0,
                        total_findings=0,
                        duration_ms=0
                    )
                )

                continue

            if isinstance(
                rule,
                BaseRepositoryRule
            ):

                (
                    repository_result,
                    repository_warnings,
                    repository_paths
                ) = self._execute_repository_rule(
                    rule,
                    parsed_files,
                    collector
                )

                rule_results.append(
                    repository_result
                )

                analyzed_paths.update(
                    repository_paths
                )

                if (
                    repository_result
                    .findings_truncated
                ):

                    repository_findings_truncated = True

                for warning in repository_warnings:

                    if len(warnings) < MAX_RULE_WARNINGS:

                        warnings.append(warning)

                    else:

                        warnings_truncated = True

                continue

            started_at = perf_counter()

            analyzed_files = 0

            failed_files = 0

            accepted_findings = 0

            findings_truncated = False

            for path, parsed_file in sorted(
                parsed_files.items()
            ):

                try:

                    if parsed_file.path != path:

                        raise ValueError(
                            "Parsed file path mismatch"
                        )

                    context = RuleContext(
                        parsed_file=parsed_file
                    )

                    findings = rule.analyze(context)

                    if not isinstance(findings, list):

                        raise TypeError(
                            "Rule must return a list"
                        )

                    for finding in findings:

                        if not isinstance(finding, Finding):

                            raise TypeError(
                                "Invalid finding type"
                            )

                        if finding.rule_id != metadata.rule_id:

                            raise ValueError(
                                "Finding rule ID mismatch"
                            )

                        if finding.location.file_path != path:

                            raise ValueError(
                                "Finding file path mismatch"
                            )

                    analyzed_files += 1

                    analyzed_paths.add(path)

                    for finding in findings:

                        status = collector.add(finding)

                        if status == CollectionStatus.ACCEPTED:

                            accepted_findings += 1

                        elif status == CollectionStatus.LIMIT_REACHED:

                            findings_truncated = True

                except Exception as exc:

                    failed_files += 1

                    logger.error(
                        "Rule %s failed: %s",
                        metadata.rule_id,
                        type(exc).__name__
                    )

                    if len(warnings) < MAX_RULE_WARNINGS:

                        warnings.append(
                            AnalysisWarning(
                                code="RULE_EXECUTION_FAILED",
                                message=(
                                    f"Rule {metadata.rule_id} "
                                    "could not analyze file"
                                ),
                                file_path=path
                            )
                        )

                    else:

                        warnings_truncated = True

            if not parsed_files:

                status = RuleExecutionStatus.SKIPPED

            elif analyzed_files == 0 and failed_files:

                status = RuleExecutionStatus.FAILED

            elif failed_files or findings_truncated:

                status = RuleExecutionStatus.PARTIAL

            else:

                status = RuleExecutionStatus.SUCCESS

            duration_ms = round(
                (perf_counter() - started_at) * 1000,
                2
            )

            rule_results.append(
                RuleExecutionResult(
                    rule_id=metadata.rule_id,

                    rule_name=metadata.name,

                    status=status,

                    analyzed_files=analyzed_files,

                    failed_files=failed_files,

                    total_findings=accepted_findings,

                    duration_ms=duration_ms,

                    findings_truncated=findings_truncated,

                    error_message=(
                        "Rule execution failed"
                        if status == RuleExecutionStatus.FAILED
                        else None
                    )
                )
            )

        return RuleEngineResult(
            findings=collector.get_findings(),

            rule_results=rule_results,

            warnings=warnings,

            findings_truncated=(collector.truncated or repository_findings_truncated),

            warnings_truncated=warnings_truncated,

            analyzed_paths=analyzed_paths
        )