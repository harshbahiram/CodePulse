from time import perf_counter

from app.analyzers.dependency_analyzer import (
    DependencyAnalyzer
)

from app.core.security_policy import (
    MAX_OSV_PACKAGES,
    MAX_OSV_ADVISORIES,
    MAX_OSV_FINDINGS
)

from app.integrations.osv.client import OSVClient

from app.integrations.osv.exceptions import OSVError

from app.integrations.osv.normalizer import (
    DependencyVersionResolver,
    OSVFindingNormalizer
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus,
    AnalysisWarning
)

from app.schemas.dependency_security import (
    DependencySecurityResult,
    DependencySecurityStatistics
)


class DependencySecurityScanner:

    def __init__(
        self,
        client_factory=OSVClient
    ):

        self.client_factory = client_factory

        self.dependency_analyzer = (
            DependencyAnalyzer()
        )

        self.resolver = DependencyVersionResolver()

        self.normalizer = OSVFindingNormalizer()

    @property
    def name(self):

        return "dependency_security_scanner"

    def analyze(
        self,
        context: RepositoryContext,
        *,
        dependency_result=None
    ) -> DependencySecurityResult:

        started = perf_counter()

        warnings = []

        findings = []

        vulnerabilities = []

        fingerprints = set()

        scan_limit_reached = False

        findings_truncated = False

        def duration():

            return (
                perf_counter() - started
            ) * 1000

        if dependency_result is None:

            dependency_result = (
                self.dependency_analyzer.analyze(
                    context
                )
            )

        if dependency_result.status in {
            AnalysisStatus.FAILED,
            AnalysisStatus.SKIPPED
        }:

            failed = (
                dependency_result.status
                == AnalysisStatus.FAILED
            )

            return DependencySecurityResult(
                analyzer_name=self.name,

                status=dependency_result.status,

                error_message=(
                    "Dependency discovery failed"
                    if failed
                    else None
                ),

                warnings=[
                    AnalysisWarning(
                        code="DEPENDENCY_DISCOVERY_UNAVAILABLE",

                        message=(
                            "Dependency information "
                            "is unavailable"
                        )
                    )
                ],

                tree_truncated=context.tree.truncated,

                duration_ms=duration()
            )

        dependencies = dependency_result.dependencies

        selected = []

        unique_packages = set()

        for dependency in sorted(
            dependencies,

            key=lambda item: (
                item.ecosystem.value,
                item.name,
                item.manifest_path,
                item.version_constraint or ""
            )
        ):

            package = self.resolver.resolve(
                dependency
            )

            if package is None:

                continue

            if (
                package not in unique_packages
                and len(unique_packages)
                >= MAX_OSV_PACKAGES
            ):

                scan_limit_reached = True

                continue

            unique_packages.add(package)

            selected.append(
                (dependency, package)
            )

        skipped = (
            len(dependencies) - len(selected)
        )

        if skipped:

            warnings.append(
                AnalysisWarning(
                    code="DEPENDENCY_VERSIONS_SKIPPED",

                    message=(
                        "Some dependency declarations "
                        "could not be evaluated as exact "
                        "package versions"
                    )
                )
            )

        if dependency_result.status == (
            AnalysisStatus.PARTIAL
        ):

            warnings.append(
                AnalysisWarning(
                    code="DEPENDENCY_DISCOVERY_PARTIAL",

                    message=(
                        "Dependency discovery was incomplete"
                    )
                )
            )

        if not selected:

            return DependencySecurityResult(
                analyzer_name=self.name,

                status=AnalysisStatus.SKIPPED,

                warnings=warnings,

                statistics=DependencySecurityStatistics(
                    total_dependencies=len(dependencies),

                    skipped_dependencies=skipped
                ),

                tree_truncated=context.tree.truncated,

                scan_limit_reached=scan_limit_reached,

                duration_ms=duration()
            )

        packages = sorted(
            unique_packages,

            key=lambda package: (
                package.ecosystem,
                package.name,
                package.version
            )
        )

        advisory_cache = {}

        queried_packages = 0

        scanned = 0

        vulnerable = 0

        try:

            with self.client_factory() as client:

                matches = client.query_batch(
                    packages
                )

                queried_packages = len(packages)

                advisory_ids = sorted({

                    identifier

                    for identifiers in matches.values()

                    for identifier in identifiers
                })

                if len(advisory_ids) > (
                    MAX_OSV_ADVISORIES
                ):

                    scan_limit_reached = True

                for identifier in advisory_ids[
                    :MAX_OSV_ADVISORIES
                ]:

                    try:

                        advisory_cache[identifier] = (
                            client.get_vulnerability(
                                identifier
                            )
                        )

                    except OSVError as error:

                        warnings.append(
                            AnalysisWarning(
                                code=error.code,

                                message=(
                                    "OSV advisory retrieval "
                                    "was incomplete"
                                )
                            )
                        )

                        break

                for dependency, package in selected:

                    identifiers = matches[package]

                    complete = all(
                        identifier in advisory_cache

                        for identifier in identifiers
                    )

                    if not complete:

                        continue

                    dependency_findings = []

                    normalization_failed = False

                    for identifier in identifiers:

                        advisory = advisory_cache[
                            identifier
                        ]

                        try:

                            normalized = (
                                self.normalizer.normalize(
                                    advisory,

                                    package,

                                    dependency.manifest_path
                                )
                            )

                        except ValueError:

                            normalization_failed = True

                            break

                        if normalized is not None:

                            dependency_findings.append(
                                normalized
                            )

                    if normalization_failed:

                        continue

                    scanned += 1

                    if dependency_findings:

                        vulnerable += 1

                    for (
                        finding,
                        details
                    ) in dependency_findings:

                        if finding.fingerprint in (
                            fingerprints
                        ):

                            continue

                        if len(findings) >= (
                            MAX_OSV_FINDINGS
                        ):

                            findings_truncated = True

                            continue

                        fingerprints.add(
                            finding.fingerprint
                        )

                        findings.append(finding)

                        vulnerabilities.append(
                            details
                        )

        except OSVError as error:

            warnings.append(
                AnalysisWarning(
                    code=error.code,

                    message=(
                        "Dependency vulnerability "
                        "scanning was incomplete"
                    )
                )
            )

        failed = len(selected) - scanned

        if failed:

            warnings.append(
                AnalysisWarning(
                    code="DEPENDENCY_SCAN_INCOMPLETE",

                    message=(
                        "Some eligible dependencies "
                        "could not be fully evaluated"
                    )
                )
            )

        if findings_truncated:

            warnings.append(
                AnalysisWarning(
                    code="OSV_FINDINGS_TRUNCATED",

                    message=(
                        "Dependency finding limit reached"
                    )
                )
            )

        status = AnalysisStatus.SUCCESS

        error_message = None

        if scanned == 0:

            status = AnalysisStatus.FAILED

            error_message = (
                "Dependency vulnerability scan failed"
            )

        elif (
            warnings
            or scan_limit_reached
            or context.tree.truncated
        ):

            status = AnalysisStatus.PARTIAL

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

                finding.location.symbol or "",

                finding.rule_id
            )
        )

        vulnerabilities.sort(
            key=lambda item: (
                item.manifest_path,
                item.package_name,
                item.declared_version,
                item.advisory_id
            )
        )

        return DependencySecurityResult(

            analyzer_name=self.name,

            status=status,

            error_message=error_message,

            warnings=warnings,

            findings=findings,

            vulnerabilities=vulnerabilities,

            statistics=DependencySecurityStatistics(
                total_dependencies=len(dependencies),

                eligible_dependencies=len(selected),

                skipped_dependencies=skipped,

                scanned_dependencies=scanned,

                failed_dependencies=failed,

                unique_packages_queried=queried_packages,

                advisories_retrieved=len(
                    advisory_cache
                ),

                vulnerable_dependencies=vulnerable,

                total_findings=len(findings)
            ),

            tree_truncated=context.tree.truncated,

            scan_limit_reached=scan_limit_reached,

            findings_truncated=findings_truncated,

            duration_ms=duration()
        )