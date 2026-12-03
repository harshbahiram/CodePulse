import hashlib
import re

from packaging.utils import canonicalize_name
from packaging.version import Version, InvalidVersion

from app.integrations.osv.client import OSVPackage

from app.schemas.dependency_security import (
    DependencyVulnerabilityDetails
)

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence,
    FindingLocation,
    FindingEvidence
)

from app.schemas.security import (
    SecurityFinding,
    SecurityMetadata,
    SecurityScannerType,
    VulnerabilityReference
)


class DependencyVersionResolver:

    @staticmethod
    def resolve(dependency):

        if dependency.is_direct_reference:

            return None

        ecosystem = dependency.ecosystem.value

        constraint = (
            dependency.version_constraint or ""
        ).strip()

        if not constraint:

            return None

        name = dependency.name

        if ecosystem == "PyPI":

            if not constraint.startswith("=="):

                return None

            version = constraint[2:].strip()

            if "*" in version:

                return None

            try:

                version = str(Version(version))

            except InvalidVersion:

                return None

            name = canonicalize_name(name)

        elif ecosystem == "npm":

            if not re.fullmatch(
                r"\d+\.\d+\.\d+"
                r"(?:-[0-9A-Za-z.-]+)?"
                r"(?:\+[0-9A-Za-z.-]+)?",
                constraint
            ):

                return None

            version = constraint

        elif ecosystem == "Maven":

            if not re.fullmatch(
                r"\d[A-Za-z0-9._-]*",
                constraint
            ):

                return None

            if constraint.upper().endswith(
                "SNAPSHOT"
            ):

                return None

            if ":" not in name:

                return None

            version = constraint

        else:

            return None

        package = OSVPackage(
            name=name,
            ecosystem=ecosystem,
            version=version
        )

        from app.integrations.osv.client import (
            OSVClient
        )

        try:

            OSVClient.validate_package(package)

        except ValueError:

            return None

        return package


class OSVFindingNormalizer:

    SEVERITY_MAP = {
        "CRITICAL": FindingSeverity.CRITICAL,
        "HIGH": FindingSeverity.HIGH,
        "MODERATE": FindingSeverity.MEDIUM,
        "MEDIUM": FindingSeverity.MEDIUM,
        "LOW": FindingSeverity.LOW
    }

    @classmethod
    def get_severity(cls, advisory):

        database_specific = advisory.get(
            "database_specific",
            {}
        )

        if not isinstance(
            database_specific,
            dict
        ):

            return FindingSeverity.INFO

        severity = database_specific.get(
            "severity"
        )

        if not isinstance(severity, str):

            return FindingSeverity.INFO

        return cls.SEVERITY_MAP.get(
            severity.upper(),
            FindingSeverity.INFO
        )

    @staticmethod
    def get_references(advisory):

        identifiers = [advisory["id"]]

        aliases = advisory.get("aliases", [])

        if isinstance(aliases, list):

            identifiers.extend(aliases[:49])

        references = []

        seen = set()

        for identifier in identifiers:

            if not isinstance(identifier, str):

                continue

            if identifier in seen:

                continue

            if not re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9._-]{0,199}",
                identifier
            ):

                continue

            if identifier.startswith("CVE-"):

                reference_type = "cve"

            elif identifier.startswith("GHSA-"):

                reference_type = "ghsa"

            else:

                reference_type = "osv"

            try:

                reference = VulnerabilityReference(
                    reference_type=reference_type,
                    identifier=identifier
                )

            except ValueError:

                continue

            seen.add(identifier)

            references.append(reference)

        return references

    @staticmethod
    def get_fixed_versions(advisory, package):

        fixed_versions = set()

        affected = advisory.get("affected", [])

        if not isinstance(affected, list):

            return []

        for item in affected:

            if not isinstance(item, dict):

                continue

            affected_package = item.get(
                "package",
                {}
            )

            if not isinstance(
                affected_package,
                dict
            ):

                continue

            name = affected_package.get("name")

            ecosystem = affected_package.get(
                "ecosystem"
            )

            if not isinstance(name, str):

                continue

            if ecosystem == "PyPI":

                name = canonicalize_name(name)

            if (
                name != package.name
                or ecosystem != package.ecosystem
            ):

                continue

            ranges = item.get("ranges", [])

            if not isinstance(ranges, list):

                continue

            for version_range in ranges:

                if not isinstance(
                    version_range,
                    dict
                ):

                    continue

                if version_range.get("type") not in {
                    "ECOSYSTEM",
                    "SEMVER"
                }:

                    continue

                events = version_range.get(
                    "events",
                    []
                )

                if not isinstance(events, list):

                    continue

                for event in events:

                    if not isinstance(event, dict):

                        continue

                    fixed = event.get("fixed")

                    if (
                        isinstance(fixed, str)
                        and re.fullmatch(
                            r"[A-Za-z0-9.!+_-]{1,100}",
                            fixed
                        )
                    ):

                        fixed_versions.add(fixed)

        return sorted(fixed_versions)[:100]

    def normalize(
        self,
        advisory,
        package,
        manifest_path
    ):

        if advisory.get("withdrawn"):

            return None

        identifier = advisory.get("id")

        from app.integrations.osv.client import (
            OSVClient
        )

        if not OSVClient.valid_identifier(
            identifier
        ):

            return None

        fixed_versions = self.get_fixed_versions(
            advisory,
            package
        )

        # Stable numeric rule ID derived from advisory ID.
        digest = hashlib.sha256(
            identifier.encode("utf-8")
        ).hexdigest()

        numeric_id = str(
            int(digest[:24], 16)
        )

        recommendation = (
            "Review the advisory and upgrade to a "
            "compatible version verified to be outside "
            "the affected version ranges."
        )

        if fixed_versions:

            recommendation += (
                " Candidate fixed versions reported "
                "by the advisory: "
                + ", ".join(fixed_versions[:5])
                + ". Verify the appropriate release "
                "for the current dependency."
            )

        finding = SecurityFinding(

            rule_id=f"DEP-{numeric_id}",

            title=(
                f"Known vulnerability in "
                f"{package.name}"
            ),

            description=(
                f"The declared version "
                f"{package.version} of "
                f"{package.name} matches OSV "
                f"advisory {identifier}."
            ),

            category=FindingCategory.SECURITY,

            finding_type=(
                FindingType.VULNERABLE_DEPENDENCY
            ),

            severity=self.get_severity(advisory),

            confidence=FindingConfidence.HIGH,

            location=FindingLocation(
                file_path=manifest_path,

                # Manifest-level finding.
                # Exact declaration line is unavailable.
                start_line=1,

                symbol=(
                    f"{package.ecosystem}:"
                    f"{package.name}@"
                    f"{package.version}"
                )[:500]
            ),

            recommendation=recommendation,

            evidence=[
                FindingEvidence(
                    description=(
                        f"Matched OSV advisory "
                        f"{identifier}"
                    )
                )
            ],

            security=SecurityMetadata(
                scanner=SecurityScannerType.OSV,

                scanner_rule_id=identifier[:100],

                references=self.get_references(
                    advisory
                )
            )
        )

        details = DependencyVulnerabilityDetails(
            package_name=package.name,

            ecosystem=package.ecosystem,

            declared_version=package.version,

            manifest_path=manifest_path,

            advisory_id=identifier,

            fixed_versions=fixed_versions,

            finding_fingerprint=finding.fingerprint
        )

        return finding, details