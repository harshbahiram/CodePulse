import ast
import json
import re
import tomllib
from defusedxml import ElementTree as ET

from collections import defaultdict
from pathlib import PurePosixPath

from app.analyzers.base import BaseAnalyzer

from app.core.file_policy import IGNORED_DIRECTORIES

from app.core.framework_policy import (
    PYTHON_FRAMEWORKS,
    PYTHON_IMPORT_ALIASES,
    JAVASCRIPT_FRAMEWORKS,
    FRAMEWORK_CONFIG_FILES,
    SPRING_BOOT_FRAMEWORK,
    EVIDENCE_SCORES,
    HIGH_CONFIDENCE_THRESHOLD,
    MEDIUM_CONFIDENCE_THRESHOLD
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus,
    AnalysisWarning
)

from app.schemas.framework import (
    EvidenceType,
    ConfidenceLevel,
    FrameworkEvidence,
    FrameworkDetection,
    FrameworkAnalysisResult
)

from app.schemas.dependency import (
    DependencyAnalysisResult,
    DependencyEcosystem
)


class FrameworkAnalyzer(
    BaseAnalyzer[FrameworkAnalysisResult]
):

    @property
    def name(self) -> str:

        return "framework_analyzer"

    def _normalize_package(
        self,
        package: str
    ) -> str:

        return re.sub(
            r"[-_.]+",
            "-",
            package.lower()
        )

    def _add_evidence(
        self,
        detections,
        framework,
        evidence_type,
        file_path,
        detail
    ):

        evidence = FrameworkEvidence(
            evidence_type=evidence_type,
            file_path=file_path,
            detail=detail
        )

        if evidence not in detections[framework]:

            detections[framework].append(evidence)

    def _get_confidence(
        self,
        score: int
    ) -> ConfidenceLevel:

        if score >= HIGH_CONFIDENCE_THRESHOLD:

            return ConfidenceLevel.HIGH

        if score >= MEDIUM_CONFIDENCE_THRESHOLD:

            return ConfidenceLevel.MEDIUM

        return ConfidenceLevel.LOW

    def _detect_python_dependency(
        self,
        requirement,
        path,
        detections
    ):

        if not isinstance(requirement, str):
            return

        requirement = requirement.strip()

        match = re.match(
            r"^([A-Za-z0-9][A-Za-z0-9._-]*)"
            r"(?=\s|[<>=!~;\[@]|$)",
            requirement
        )

        if match is None:
            return

        package = self._normalize_package(
            match.group(1)
        )

        framework = PYTHON_FRAMEWORKS.get(package)

        if framework is not None:

            self._add_evidence(
                detections,
                framework,
                EvidenceType.DEPENDENCY,
                path,
                f"Declared dependency: {package}"
            )

    def _detect_requirements(
        self,
        content,
        path,
        detections
    ):

        for line in content.splitlines():

            line = line.strip()

            if not line or line.startswith(("#", "-")):
                continue

            self._detect_python_dependency(
                line,
                path,
                detections
            )

    def _detect_pyproject(
        self,
        content,
        path,
        detections
    ):

        data = tomllib.loads(content)

        project = data.get("project", {})

        dependencies = project.get(
            "dependencies",
            []
        )

        if isinstance(dependencies, list):

            for dependency in dependencies:

                self._detect_python_dependency(
                    dependency,
                    path,
                    detections
                )

        poetry = data.get(
            "tool", {}
        ).get("poetry", {})

        poetry_dependencies = poetry.get(
            "dependencies",
            {}
        )

        if isinstance(poetry_dependencies, dict):

            for dependency in poetry_dependencies:

                self._detect_python_dependency(
                    dependency,
                    path,
                    detections
                )

    def _detect_pipfile(
        self,
        content,
        path,
        detections
    ):

        data = tomllib.loads(content)

        packages = data.get("packages", {})

        if isinstance(packages, dict):

            for package in packages:

                self._detect_python_dependency(
                    package,
                    path,
                    detections
                )

    def _detect_package_json(
        self,
        content,
        path,
        detections
    ):

        data = json.loads(content)

        if not isinstance(data, dict):

            raise ValueError(
                "package.json must contain an object"
            )

        for section in (
            "dependencies",
            "devDependencies",
            "peerDependencies"
        ):

            dependencies = data.get(section, {})

            if not isinstance(dependencies, dict):
                continue

            for package in dependencies:

                framework = JAVASCRIPT_FRAMEWORKS.get(
                    package
                )

                if framework is not None:

                    self._add_evidence(
                        detections,
                        framework,
                        EvidenceType.DEPENDENCY,
                        path,
                        f"{section}: {package}"
                    )

    def _detect_python_imports(
        self,
        content,
        path,
        detections
    ):

        tree = ast.parse(content)

        packages = set()

        for node in ast.walk(tree):

            if isinstance(node, ast.Import):

                for alias in node.names:

                    packages.add(
                        alias.name.split(".")[0]
                    )

            elif isinstance(node, ast.ImportFrom):

                if node.module and node.level == 0:

                    packages.add(
                        node.module.split(".")[0]
                    )

        for package in sorted(packages):

            normalized = PYTHON_IMPORT_ALIASES.get(
                package,
                package
            )

            framework = PYTHON_FRAMEWORKS.get(
                normalized
            )

            if framework is not None:

                self._add_evidence(
                    detections,
                    framework,
                    EvidenceType.SOURCE_IMPORT,
                    path,
                    f"Imported module: {package}"
                )

    def _detect_maven(
        self,
        content,
        path,
        detections
    ):

        # Reject XML document type and entity declarations.
        if re.search(
            r"<!\s*(DOCTYPE|ENTITY)",
            content,
            flags=re.IGNORECASE
        ):

            raise ValueError(
                "Unsupported XML declaration"
            )

        root = ET.fromstring(content, forbid_dtd=True)

        candidates = (
            root.findall("./{*}parent")
            + root.findall(
                "./{*}dependencies/{*}dependency"
            )
        )

        for element in candidates:

            group = element.find("{*}groupId")

            artifact = element.find("{*}artifactId")

            if group is None or artifact is None:
                continue

            group_name = (group.text or "").strip()

            artifact_name = (artifact.text or "").strip()

            if (
                group_name == "org.springframework.boot"
                and artifact_name.startswith("spring-boot")
            ):

                self._add_evidence(
                    detections,
                    SPRING_BOOT_FRAMEWORK,
                    EvidenceType.DEPENDENCY,
                    path,
                    f"Maven dependency: {artifact_name}"
                )

    def _is_content_candidate(
        self,
        path: PurePosixPath
    ) -> bool:

        filename = path.name.lower()

        return (
            path.suffix.lower() in {".py", ".pyi"}
            or filename in {
                "pyproject.toml",
                "pipfile",
                "package.json",
                "pom.xml"
            }
            or (
                filename.startswith("requirements")
                and filename.endswith(".txt")
            )
        )

    def _process_content(
        self,
        path,
        content,
        detections
    ):

        filename = PurePosixPath(path).name.lower()

        extension = PurePosixPath(path).suffix.lower()

        if (
            filename.startswith("requirements")
            and filename.endswith(".txt")
        ):

            self._detect_requirements(
                content,
                path,
                detections
            )

        elif filename == "pyproject.toml":

            self._detect_pyproject(
                content,
                path,
                detections
            )

        elif filename == "pipfile":

            self._detect_pipfile(
                content,
                path,
                detections
            )

        elif filename == "package.json":

            self._detect_package_json(
                content,
                path,
                detections
            )

        elif filename == "pom.xml":

            self._detect_maven(
                content,
                path,
                detections
            )

        elif extension in {".py", ".pyi"}:

            self._detect_python_imports(
                content,
                path,
                detections
            )

    def analyze(
        self,
        context: RepositoryContext,
        *,
        dependency_result: DependencyAnalysisResult | None = None
    ) -> FrameworkAnalysisResult:

        detections = defaultdict(list)
        warnings = []

        if dependency_result is not None:

            self._detect_declared_frameworks(
                dependency_result,
                detections
            )

            if dependency_result.status != AnalysisStatus.SUCCESS:
                warnings.append(
                    AnalysisWarning(
                        code="INCOMPLETE_FRAMEWORK_DEPENDENCIES",
                        message=(
                            "Framework detection used an "
                            "incomplete dependency analysis result"
                        )
                    )
                )

        analyzed_content_files = 0

        missing_content_files = 0

        for entry in sorted(
            context.tree.entries,
            key=lambda item: item.path
        ):

            if not entry.is_file:
                continue

            path = PurePosixPath(entry.path)

            if any(
                part.lower() in IGNORED_DIRECTORIES
                for part in path.parts[:-1]
            ):
                continue

            filename = path.name.lower()

            framework = FRAMEWORK_CONFIG_FILES.get(
                filename
            )

            if framework is not None:

                self._add_evidence(
                    detections,
                    framework,
                    EvidenceType.CONFIGURATION,
                    entry.path,
                    f"Configuration file: {filename}"
                )

            if (
                dependency_result is not None
                and path.suffix.lower() not in {".py", ".pyi"}
                and filename != "pom.xml"
            ):
                continue

            if not self._is_content_candidate(path):
                continue

            if entry.size == 0:
                continue

            file_content = context.file_contents.get(
                entry.path
            )

            if file_content is None:

                missing_content_files += 1

                continue

            try:

                self._process_content(
                    entry.path,
                    file_content.content,
                    detections
                )

                analyzed_content_files += 1

            except (
                SyntaxError,
                ValueError,
                TypeError,
                AttributeError,
                RecursionError,
                ET.ParseError
            ):

                warnings.append(
                    AnalysisWarning(
                        code="FRAMEWORK_PARSE_ERROR",
                        message=(
                            "Unable to inspect file content"
                        ),
                        file_path=entry.path
                    )
                )

        frameworks = []

        for framework, evidence in detections.items():

            name, category, language = framework

            evidence_types = {
                item.evidence_type.value
                for item in evidence
            }

            score = min(
                100,
                sum(
                    EVIDENCE_SCORES[item]
                    for item in evidence_types
                )
            )

            frameworks.append(
                FrameworkDetection(
                    name=name,
                    category=category,
                    language=language,
                    confidence=self._get_confidence(score),
                    confidence_score=score,
                    evidence=sorted(
                        evidence,
                        key=lambda item: (
                            item.file_path,
                            item.evidence_type.value,
                            item.detail
                        )
                    )
                )
            )

        frameworks.sort(
            key=lambda item: (
                -item.confidence_score,
                item.name
            )
        )

        if missing_content_files:

            warnings.append(
                AnalysisWarning(
                    code="MISSING_FRAMEWORK_CONTENT",
                    message=(
                        f"{missing_content_files} candidate "
                        "files were unavailable for inspection"
                    )
                )
            )

        if context.tree.truncated:

            warnings.append(
                AnalysisWarning(
                    code="TREE_TRUNCATED",
                    message=(
                        "Framework detection is based on "
                        "an incomplete repository tree"
                    )
                )
            )

        status = (
            AnalysisStatus.PARTIAL
            if warnings
            else AnalysisStatus.SUCCESS
        )

        return FrameworkAnalysisResult(
            analyzer_name=self.name,
            status=status,
            warnings=warnings,
            frameworks=frameworks,
            total_frameworks=len(frameworks),
            analyzed_content_files=analyzed_content_files,
            missing_content_files=missing_content_files,
            tree_truncated=context.tree.truncated
        )

    def _detect_declared_frameworks(
        self,
        dependency_result: DependencyAnalysisResult,
        detections
    ):

        for dependency in dependency_result.dependencies:

            framework = None

            if dependency.ecosystem == DependencyEcosystem.PYPI:

                package = self._normalize_package(
                    dependency.name
                )

                framework = PYTHON_FRAMEWORKS.get(
                    package
                )

            elif dependency.ecosystem == DependencyEcosystem.NPM:

                framework = JAVASCRIPT_FRAMEWORKS.get(
                    dependency.name
                )

            elif dependency.ecosystem == DependencyEcosystem.MAVEN:

                group, _, artifact = (
                    dependency.name.partition(":")
                )

                if (
                    group == "org.springframework.boot"
                    and artifact.startswith("spring-boot")
                ):

                    framework = SPRING_BOOT_FRAMEWORK

            if framework is None:

                continue

            self._add_evidence(
                detections,
                framework,
                EvidenceType.DEPENDENCY,
                dependency.manifest_path,
                f"Declared dependency: {dependency.name}"
            )
