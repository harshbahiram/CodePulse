import ast
import re

from pathlib import PurePosixPath
from time import perf_counter

from app.core.security_policy import (
    SECURITY_TEXT_EXTENSIONS,
    SECURITY_PYTHON_EXTENSIONS,
    SECRET_PLACEHOLDERS,
    MIN_SECRET_LENGTH,
    MAX_SECRET_CANDIDATE_LENGTH,
    MIN_GENERIC_SECRET_ENTROPY,
    HIGH_SECRET_ENTROPY,
    MAX_SECURITY_SOURCE_BYTES,
    MAX_SECURITY_LINE_LENGTH,
    MAX_SECURITY_WARNINGS,
    MAX_SECRET_SCAN_FILES,
    MAX_SECRET_SCAN_BYTES,
    MAX_SECRET_FINDINGS,
    MAX_SECRET_FINDINGS_PER_FILE,
    REDACTED_SECRET
)

from app.schemas.finding import (
    FindingLocation,
    FindingEvidence,
    FindingSeverity,
    FindingConfidence,
    FindingType
)

from app.schemas.security import (
    SecurityFinding,
    SecurityMetadata,
    SecurityScannerType,
    VulnerabilityReference
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus,
    AnalysisWarning
)

from app.schemas.secret_scan import (
    SecretScanResult,
    SecretScanStatistics
)

from app.scanners.security.secret_patterns import (
    SECRET_PATTERNS,
    ASSIGNMENT_PATTERN
)

from app.utils.entropy import (
    calculate_shannon_entropy
)

from app.parsers.python_parser import PythonASTParser

from app.parsers.exceptions import PythonParserError

class SecretScanner:

    def __init__(self):

        self.parser = PythonASTParser()

    @property
    def name(self) -> str:

        return "secret_scanner"

    @staticmethod
    def is_supported_file(path: str) -> bool:

        extension = PurePosixPath(
            path
        ).suffix.lower()

        return extension in SECURITY_TEXT_EXTENSIONS

    @staticmethod
    def classify_name(name: str) -> str | None:

        normalized = re.sub(
            r"([a-z0-9])([A-Z])",
            r"\1_\2",
            name
        ).lower().replace("-", "_")

        if normalized.endswith((
            "_hash",
            "_length",
            "_name",
            "_file",
            "_path",
            "_url",
            "_enabled",
            "_expiry",
            "_timeout"
        )):

            return None

        if (
            "password" in normalized
            or "passwd" in normalized
            or normalized == "pwd"
        ):

            return "SEC-001"

        if (
            "api_key" in normalized
            or "apikey" in normalized
            or normalized == "access_key"
        ):

            return "SEC-002"

        if (
            "secret" in normalized
            or "token" in normalized
            or normalized in {
                "credential",
                "credentials",
                "auth_key"
            }
        ):

            return "SEC-007"

        return None

    @staticmethod
    def is_placeholder(value: str) -> bool:

        normalized = value.strip().lower()

        if not normalized:

            return True

        if normalized in SECRET_PLACEHOLDERS:

            return True

        if normalized.startswith((
            "${",
            "{{",
            "<your",
            "your_",
            "replace_with_",
            "insert_your_"
        )):

            return True

        if (
            normalized.startswith("<")
            and normalized.endswith(">")
        ):

            return True

        if normalized in {
            "********",
            "xxxxxxxx",
            "[redacted]"
        }:

            return True

        return False

    def evaluate_candidate(
        self,
        name: str,
        value: str
    ):

        rule_id = self.classify_name(name)

        if rule_id is None:

            return None

        if len(value) > MAX_SECRET_CANDIDATE_LENGTH:

            return None

        if self.is_placeholder(value):

            return None

        entropy = calculate_shannon_entropy(value)

        if rule_id == "SEC-001":

            if len(value) < 4:

                return None

            return (
                rule_id,
                "Potential hardcoded password",
                FindingSeverity.HIGH,
                FindingConfidence.MEDIUM,
                entropy
            )

        if len(value) < MIN_SECRET_LENGTH:

            return None

        if (
            rule_id == "SEC-007"
            and entropy < MIN_GENERIC_SECRET_ENTROPY
        ):

            return None

        confidence = (
            FindingConfidence.HIGH

            if entropy >= HIGH_SECRET_ENTROPY

            else FindingConfidence.MEDIUM
        )

        title = (
            "Potential hardcoded API key"

            if rule_id == "SEC-002"

            else "Potential hardcoded secret"
        )

        return (
            rule_id,
            title,
            FindingSeverity.HIGH,
            confidence,
            entropy
        )

    @staticmethod
    def _create_finding(
        *,
        path: str,
        line_number: int,
        column: int,
        rule_id: str,
        title: str,
        severity: FindingSeverity,
        confidence: FindingConfidence,
        cwe_id: str = "CWE-798",
        entropy: float | None = None
    ) -> SecurityFinding:

        evidence = [
            FindingEvidence(
                description=(
                    f"Potential credential detected: "
                    f"{REDACTED_SECRET}"
                )
            )
        ]

        if entropy is not None:

            evidence.append(
                FindingEvidence(
                    description=(
                        "Character entropy of the "
                        "credential candidate"
                    ),

                    metric_name="shannon_entropy",

                    observed_value=entropy
                )
            )

        return SecurityFinding(
            rule_id=rule_id,

            title=title,

            description=(
                "A credential-like value was detected "
                "in repository content. Its validity "
                "has not been verified."
            ),

            finding_type=FindingType.HARDCODED_SECRET,

            severity=severity,

            confidence=confidence,

            location=FindingLocation(
                file_path=path,

                start_line=line_number,

                start_column=column
            ),

            evidence=evidence,

            recommendation=(
                "Review the detected value. If it is "
                "a valid exposed credential, revoke or "
                "rotate it and move credential management "
                "to a secure secrets manager or "
                "environment configuration."
            ),

            security=SecurityMetadata(
                scanner=SecurityScannerType.SECRET_SCANNER,

                scanner_rule_id=rule_id,

                references=[
                    VulnerabilityReference(
                        reference_type="cwe",

                        identifier=cwe_id
                    )
                ]
            )
        )

    def _scan_text_line(
        self,
        path: str,
        line: str,
        line_number: int
    ):

        if len(line) > MAX_SECURITY_LINE_LENGTH:

            return

        specific_spans = []

        for pattern in SECRET_PATTERNS:

            for match in pattern.pattern.finditer(line):

                value = (
                    match.group("secret")

                    if "secret" in match.groupdict()

                    else match.group(0)
                )

                if self.is_placeholder(value):

                    continue

                if len(value) > MAX_SECRET_CANDIDATE_LENGTH:

                    continue

                specific_spans.append(match.span())

                yield self._create_finding(
                    path=path,

                    line_number=line_number,

                    column=len(
                        line[:match.start()].encode("utf-8")
                    ),

                    rule_id=pattern.rule_id,

                    title=pattern.title,

                    severity=pattern.severity,

                    confidence=pattern.confidence,

                    cwe_id=pattern.cwe_id
                )

        for match in ASSIGNMENT_PATTERN.finditer(line):

            start, end = match.span("secret")

            if any(
                start < right and end > left

                for left, right in specific_spans
            ):

                continue

            candidate = self.evaluate_candidate(
                match.group("name"),

                match.group("secret")
            )

            if candidate is None:

                continue

            rule_id, title, severity, confidence, entropy = (
                candidate
            )

            yield self._create_finding(
                path=path,

                line_number=line_number,

                column=len(
                    line[:start].encode("utf-8")
                ),

                rule_id=rule_id,

                title=title,

                severity=severity,

                confidence=confidence,

                entropy=entropy
            )

    @staticmethod
    def _get_assignment_name(node):

        if isinstance(node, ast.Name):

            return node.id

        if isinstance(node, ast.Attribute):

            return node.attr

        return None

    def _scan_python_ast(
        self,
        path: str,
        source: str
    ):

        parsed = self.parser.parse(
            path,
            source
        )

        for node in ast.walk(parsed.tree):

            if isinstance(node, ast.Assign):

                targets = node.targets

                value = node.value

            elif isinstance(node, ast.AnnAssign):

                targets = [node.target]

                value = node.value

            else:

                continue

            if not isinstance(value, ast.Constant):

                continue

            if not isinstance(value.value, str):

                continue

            for target in targets:

                name = self._get_assignment_name(
                    target
                )

                if name is None:

                    continue

                candidate = self.evaluate_candidate(
                    name,

                    value.value
                )

                if candidate is None:

                    continue

                (
                    rule_id,
                    title,
                    severity,
                    confidence,
                    entropy
                ) = candidate

                yield self._create_finding(
                    path=path,

                    line_number=value.lineno,

                    column=value.col_offset,

                    rule_id=rule_id,

                    title=title,

                    severity=severity,

                    confidence=confidence,

                    entropy=entropy
                )

    def scan_file(
        self,
        path: str,
        source: str
    ) -> tuple[list[SecurityFinding], bool]:

        if not isinstance(source, str):

            raise TypeError(
                "Source must be a string"
            )

        if not self.is_supported_file(path):

            return [], False

        if len(source.encode("utf-8")) > (
            MAX_SECURITY_SOURCE_BYTES
        ):

            return [], True

        findings = []

        seen = set()

        specific_lines = set()

        truncated = False

        def add_finding(finding):

            nonlocal truncated

            key = (
                finding.rule_id,

                finding.location.start_line
            )

            if key in seen:

                return

            if len(findings) >= MAX_SECRET_FINDINGS_PER_FILE:

                truncated = True

                return

            seen.add(key)

            findings.append(finding)

        for line_number, line in enumerate(
            source.splitlines(),
            start=1
        ):

            if len(line) > MAX_SECURITY_LINE_LENGTH:

                truncated = True

                continue

            for finding in self._scan_text_line(
                path,
                line,
                line_number
            ):

                if finding.rule_id in {
                    "SEC-003",
                    "SEC-004",
                    "SEC-005",
                    "SEC-006"
                }:

                    specific_lines.add(line_number)

                add_finding(finding)

        if PurePosixPath(path).suffix.lower() in (
            SECURITY_PYTHON_EXTENSIONS
        ):

            try:

                for finding in self._scan_python_ast(
                    path,
                    source
                ):

                    if finding.location.start_line in (
                        specific_lines
                    ):

                        continue

                    add_finding(finding)

            except PythonParserError:

                # Text scanning still produced usable results.
                # AST coverage is incomplete.

                truncated = True

        findings.sort(
            key=lambda finding: (
                finding.location.start_line,

                finding.location.start_column or 0,

                finding.rule_id
            )
        )

        return findings, truncated

    def analyze(
        self,
        context: RepositoryContext
    ) -> SecretScanResult:

        started = perf_counter()

        findings = []

        warnings = []

        scanned_files = 0

        skipped_files = 0

        failed_files = 0

        scanned_bytes = 0

        findings_truncated = False

        scan_limit_reached = False

        incomplete_file_scan = False

        warnings_truncated = False

        candidates = sorted(
            entry.path

            for entry in context.tree.entries

            if entry.is_file

            and self.is_supported_file(entry.path)
        )

        def add_warning(code, message, path=None):

            nonlocal warnings_truncated

            if len(warnings) >= MAX_SECURITY_WARNINGS - 1:

                warnings_truncated = True

                return

            warnings.append(
                AnalysisWarning(
                    code=code,

                    message=message,

                    file_path=path
                )
            )

        for path in candidates:

            content = context.file_contents.get(path)

            if content is None:

                skipped_files += 1

                continue

            source = content.content

            try:

                source_bytes = len(
                    source.encode("utf-8")
                )

                if source_bytes > MAX_SECURITY_SOURCE_BYTES:

                    skipped_files += 1

                    scan_limit_reached = True

                    continue

                if (
                    scanned_files + failed_files
                    >= MAX_SECRET_SCAN_FILES

                    or scanned_bytes + source_bytes
                    > MAX_SECRET_SCAN_BYTES
                ):

                    skipped_files += 1

                    scan_limit_reached = True

                    continue

                scanned_bytes += source_bytes

                file_findings, incomplete = self.scan_file(
                    path,

                    source
                )

                scanned_files += 1

                if incomplete:

                    incomplete_file_scan = True

                    add_warning(
                        "SECRET_FILE_SCAN_INCOMPLETE",

                        "File scanning was incomplete",

                        path
                    )

                remaining = (
                    MAX_SECRET_FINDINGS
                    - len(findings)
                )

                if len(file_findings) > remaining:

                    findings_truncated = True

                findings.extend(
                    file_findings[:remaining]
                )

            except Exception:

                failed_files += 1

                add_warning(
                    "SECRET_FILE_SCAN_FAILED",

                    "Secret scanning failed for a file",

                    path
                )

        if skipped_files:

            add_warning(
                "SECRET_FILES_SKIPPED",

                "Some candidate files were not scanned"
            )

        if scan_limit_reached:

            add_warning(
                "SECRET_SCAN_LIMIT_REACHED",

                "Secret scanning resource limits were reached"
            )

        if findings_truncated:

            add_warning(
                "SECRET_FINDINGS_TRUNCATED",

                "Additional secret findings were omitted"
            )

        if context.tree.truncated:

            add_warning(
                "SECRET_TREE_TRUNCATED",

                "Repository tree coverage is incomplete"
            )

        if warnings_truncated:

            warnings.append(
                AnalysisWarning(
                    code="SECRET_WARNINGS_TRUNCATED",

                    message="Additional warnings were omitted"
                )
            )

        if scanned_files == 0:

            status = (
                AnalysisStatus.FAILED

                if failed_files

                else AnalysisStatus.SKIPPED
            )

        elif (
            skipped_files

            or failed_files

            or findings_truncated

            or incomplete_file_scan

            or scan_limit_reached

            or context.tree.truncated
        ):

            status = AnalysisStatus.PARTIAL

        else:

            status = AnalysisStatus.SUCCESS

        affected_files = {
            finding.location.file_path

            for finding in findings
        }

        return SecretScanResult(
            analyzer_name=self.name,

            status=status,

            error_message=(
                "Secret scanning failed"

                if status == AnalysisStatus.FAILED

                else None
            ),

            findings=findings,

            statistics=SecretScanStatistics(
                total_candidate_files=len(candidates),

                scanned_files=scanned_files,

                skipped_files=skipped_files,

                failed_files=failed_files,

                scanned_bytes=scanned_bytes,

                total_findings=len(findings),

                affected_files=len(affected_files)
            ),

            tree_truncated=context.tree.truncated,

            findings_truncated=(
                findings_truncated
                or incomplete_file_scan
            ),

            scan_limit_reached=scan_limit_reached,

            warnings=warnings,

            duration_ms=round(
                (perf_counter() - started) * 1000,
                2
            )
        )