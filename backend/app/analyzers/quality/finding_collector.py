from collections import Counter
from enum import Enum

from app.schemas.finding import (
    Finding,
    FindingSeverity
)

from app.core.quality_policy import (
    MAX_FINDINGS_PER_FILE,
    MAX_FINDINGS_PER_RULE,
    MAX_TOTAL_FINDINGS
)


SEVERITY_PRIORITY = {
    FindingSeverity.CRITICAL: 0,
    FindingSeverity.HIGH: 1,
    FindingSeverity.MEDIUM: 2,
    FindingSeverity.LOW: 3,
    FindingSeverity.INFO: 4
}


class CollectionStatus(str, Enum):

    ACCEPTED = "accepted"

    DUPLICATE = "duplicate"

    LIMIT_REACHED = "limit_reached"


class FindingCollector:

    def __init__(self):

        self._findings: dict[str, Finding] = {}

        self._file_counts = Counter()

        self._rule_counts = Counter()

        self.duplicate_count = 0

        self.rejected_count = 0

        self.truncated = False

    def add(
        self,
        finding: Finding
    ) -> CollectionStatus:

        fingerprint = finding.fingerprint

        if fingerprint in self._findings:

            self.duplicate_count += 1

            return CollectionStatus.DUPLICATE

        file_path = finding.location.file_path

        rule_id = finding.rule_id

        if (
            len(self._findings) >= MAX_TOTAL_FINDINGS
            or self._file_counts[file_path]
            >= MAX_FINDINGS_PER_FILE
            or self._rule_counts[rule_id]
            >= MAX_FINDINGS_PER_RULE
        ):

            self.rejected_count += 1

            self.truncated = True

            return CollectionStatus.LIMIT_REACHED

        self._findings[fingerprint] = finding

        self._file_counts[file_path] += 1

        self._rule_counts[rule_id] += 1

        return CollectionStatus.ACCEPTED

    def get_findings(self) -> list[Finding]:

        return sorted(
            self._findings.values(),
            key=lambda finding: (
                SEVERITY_PRIORITY[finding.severity],
                finding.location.file_path,
                finding.location.start_line,
                finding.location.start_column or 0,
                finding.rule_id,
                finding.fingerprint
            )
        )

    @property
    def total_findings(self) -> int:

        return len(self._findings)