from app.core.security_scoring_policy import (
    SEVERITY_PRIORITY,
    CONFIDENCE_PRIORITY,
    SCANNER_PRIORITY,
)

from app.schemas.finding import FindingType

from app.schemas.security import (
    SecurityFinding,
    SecurityScannerType,
)

from app.schemas.security_assessment import (
    SecurityFindingGroup,
    SecurityDeduplicationResult,
)


class SecurityFindingDeduplicator:

    CROSS_SCANNER_TYPES = frozenset({
        FindingType.SQL_INJECTION,
        FindingType.COMMAND_INJECTION,
        FindingType.DANGEROUS_FUNCTION,
        FindingType.INSECURE_CRYPTOGRAPHY,
        FindingType.INSECURE_RANDOMNESS,
        FindingType.UNSAFE_DESERIALIZATION,
        FindingType.INSECURE_TRANSPORT,
    })

    CROSS_SCANNER_SOURCES = frozenset({
        SecurityScannerType.CUSTOM_AST,
        SecurityScannerType.BANDIT,
    })

    @staticmethod
    def _sort_key(finding: SecurityFinding):

        return (
            SEVERITY_PRIORITY[finding.severity],
            CONFIDENCE_PRIORITY[finding.confidence],
            SCANNER_PRIORITY.get(
                finding.security.scanner.value,
                99,
            ),
            finding.location.file_path,
            finding.location.start_line,
            finding.rule_id,
            finding.fingerprint,
        )

    @staticmethod
    def _cwe_identifiers(finding):

        return {
            reference.identifier

            for reference in finding.security.references

            if reference.reference_type == "cwe"
        }

    def _cross_scanner_key(self, finding):

        if finding.security.scanner not in (
            self.CROSS_SCANNER_SOURCES
        ):
            return None

        if finding.finding_type not in (
            self.CROSS_SCANNER_TYPES
        ):
            return None

        location = finding.location

        if location.start_column is None:
            return None

        return (
            location.file_path,
            location.start_line,
            location.start_column,
            finding.finding_type.value,
        )

    def _can_merge(self, first, second):

        if first.fingerprint == second.fingerprint:
            return True

        if (
            first.security.scanner
            == second.security.scanner
        ):
            return False

        first_key = self._cross_scanner_key(first)

        second_key = self._cross_scanner_key(second)

        if (
            first_key is None
            or second_key is None
            or first_key != second_key
        ):
            return False

        first_cwes = self._cwe_identifiers(first)

        second_cwes = self._cwe_identifiers(second)

        if not first_cwes or not second_cwes:
            return False

        return bool(first_cwes & second_cwes)

    def deduplicate(
        self,
        findings: list[SecurityFinding],
    ) -> SecurityDeduplicationResult:

        ordered = sorted(
            findings,
            key=self._sort_key,
        )

        grouped = []

        fingerprint_index = {}

        location_index = {}

        for finding in ordered:

            fingerprint = finding.fingerprint

            if fingerprint in fingerprint_index:

                group_index = fingerprint_index[
                    fingerprint
                ]

                grouped[group_index].append(finding)

                continue

            key = self._cross_scanner_key(finding)

            matched_index = None

            if key is not None:

                for index in location_index.get(key, []):

                    group = grouped[index]

                    primary = group[0]

                    existing_scanners = {
                        item.security.scanner
                        for item in group
                    }

                    if (
                        finding.security.scanner
                        in existing_scanners
                    ):
                        continue

                    if self._can_merge(
                        primary,
                        finding,
                    ):
                        matched_index = index

                        break

            if matched_index is not None:

                grouped[matched_index].append(finding)

                fingerprint_index[fingerprint] = (
                    matched_index
                )

                continue

            group_index = len(grouped)

            grouped.append([finding])

            fingerprint_index[fingerprint] = group_index

            if key is not None:

                location_index.setdefault(
                    key,
                    [],
                ).append(group_index)

        groups = []

        for group in grouped:

            scanners = sorted(
                {
                    finding.security.scanner
                    for finding in group
                },
                key=lambda scanner: scanner.value,
            )

            groups.append(
                SecurityFindingGroup(
                    primary_finding=group[0],
                    supporting_findings=group[1:],
                    scanners=scanners,
                )
            )

        return SecurityDeduplicationResult(
            groups=groups,
            original_findings=len(findings),
            unique_findings=len(groups),
            duplicate_findings=(
                len(findings) - len(groups)
            ),
        )