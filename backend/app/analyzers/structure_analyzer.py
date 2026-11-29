import json
import tomllib

from collections import defaultdict
from pathlib import PurePosixPath

from app.analyzers.base import BaseAnalyzer

from app.analyzers.framework_analyzer import (
    FrameworkAnalyzer
)

from app.analyzers.dependency_analyzer import (
    DependencyAnalyzer
)

from app.core.file_policy import (
    IGNORED_DIRECTORIES
)

from app.core.structure_policy import (
    DIRECTORY_ROLES,
    PROJECT_MANIFESTS,
    WORKSPACE_FILES,
    SOURCE_EXTENSIONS,
    CONFIGURATION_EXTENSIONS,
    DOCUMENTATION_EXTENSIONS,
    TEST_DIRECTORY_NAMES
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus,
    AnalysisWarning
)

from app.schemas.framework import (
    FrameworkAnalysisResult
)

from app.schemas.dependency import (
    DependencyAnalysisResult
)

from app.schemas.structure import (
    ProjectType,
    RepositoryOrganization,
    DirectoryClassification,
    ProjectRoot,
    StructureEvidence,
    StructureStatistics,
    StructureAnalysisResult
)


class StructureAnalyzer(
    BaseAnalyzer[StructureAnalysisResult]
):

    def __init__(self):

        self.framework_analyzer = FrameworkAnalyzer()

        self.dependency_analyzer = DependencyAnalyzer()

    @property
    def name(self) -> str:

        return "structure_analyzer"

    def _is_ignored(
        self,
        path: PurePosixPath
    ) -> bool:

        return any(
            part.lower() in IGNORED_DIRECTORIES
            for part in path.parts[:-1]
        )

    def _is_test_file(
        self,
        path: PurePosixPath
    ) -> bool:

        filename = path.name.lower()

        directories = {
            part.lower()
            for part in path.parts[:-1]
        }

        return (
            bool(
                directories.intersection(
                    TEST_DIRECTORY_NAMES
                )
            )
            or filename.startswith("test_")
            or filename.endswith("_test.py")
            or ".test." in filename
            or ".spec." in filename
        )

    def _classify_file(
        self,
        path: PurePosixPath
    ) -> str:

        filename = path.name.lower()

        extension = path.suffix.lower()

        if self._is_test_file(path):

            return "test"

        if (
            filename in PROJECT_MANIFESTS
            or filename in WORKSPACE_FILES
            or (
                filename.startswith("requirements")
                and filename.endswith(".txt")
            )
            or extension in CONFIGURATION_EXTENSIONS
            or filename == "dockerfile"
            or filename.startswith("dockerfile.")
            or extension in {".tf", ".tfvars"}
        ):

            return "configuration"

        if extension in SOURCE_EXTENSIONS:

            return "source"

        if extension in DOCUMENTATION_EXTENSIONS:

            return "documentation"

        return "other"

    def _classify_directories(
        self,
        files
    ) -> list[DirectoryClassification]:

        directory_counts = defaultdict(int)

        for entry in files:

            path = PurePosixPath(entry.path)

            for parent in path.parents:

                if parent == PurePosixPath("."):

                    continue

                directory_counts[
                    parent.as_posix()
                ] += 1

        directories = []

        for path, count in sorted(
            directory_counts.items()
        ):

            directory = PurePosixPath(path)

            role = DIRECTORY_ROLES.get(
                directory.name.lower(),
                "unknown"
            )

            directories.append(
                DirectoryClassification(
                    path=path,
                    role=role,
                    depth=len(directory.parts),
                    file_count=count
                )
            )

        return directories

    def _detect_project_roots(
        self,
        files
    ) -> dict[str, list[str]]:

        roots = defaultdict(list)

        for entry in files:

            path = PurePosixPath(entry.path)

            if path.name.lower() in PROJECT_MANIFESTS:

                root = path.parent.as_posix()

                roots[root].append(
                    entry.path
                )

        return {
            root: sorted(manifests)
            for root, manifests in sorted(
                roots.items()
            )
        }

    def _find_owner_root(
        self,
        file_path: str,
        roots: list[str]
    ) -> str | None:

        path = PurePosixPath(file_path)

        candidates = []

        for root in roots:

            if root == ".":

                candidates.append(root)

            elif path.is_relative_to(
                PurePosixPath(root)
            ):

                candidates.append(root)

        if not candidates:

            return None

        return max(
            candidates,
            key=lambda root: len(
                PurePosixPath(root).parts
            )
        )

    def _classify_project_type(
        self,
        categories: set[str],
        has_infrastructure: bool = False,
        has_library_evidence: bool = False
    ) -> ProjectType:

        if "full_stack" in categories:

            return ProjectType.FULL_STACK

        if (
            "backend" in categories
            and "frontend" in categories
        ):

            return ProjectType.FULL_STACK

        if "backend" in categories:

            return ProjectType.BACKEND

        if "frontend" in categories:

            return ProjectType.FRONTEND

        if "machine_learning" in categories:

            return ProjectType.MACHINE_LEARNING

        if "application" in categories:

            return ProjectType.APPLICATION

        if has_library_evidence:

            return ProjectType.LIBRARY

        if has_infrastructure:

            return ProjectType.INFRASTRUCTURE

        return ProjectType.UNKNOWN

    def _has_library_evidence(
        self,
        context,
        manifests
    ) -> bool:

        for path in manifests:

            file_content = context.file_contents.get(
                path
            )

            if file_content is None:

                continue

            filename = PurePosixPath(path).name.lower()

            try:

                if filename == "package.json":

                    data = json.loads(
                        file_content.content
                    )

                    if not isinstance(data, dict):

                        continue

                    if (
                        data.get("private") is not True
                        and data.get("name")
                        and (
                            data.get("exports")
                            or data.get("types")
                        )
                    ):

                        return True

                elif filename == "pyproject.toml":

                    data = tomllib.loads(
                        file_content.content
                    )

                    project = data.get(
                        "project", {}
                    )

                    classifiers = project.get(
                        "classifiers", []
                    )

                    if any(
                        isinstance(item, str)
                        and item.startswith(
                            "Topic :: Software Development :: Libraries"
                        )
                        for item in classifiers
                    ):

                        return True

            except (
                ValueError,
                TypeError,
                AttributeError,
                RecursionError
            ):

                continue

        return False

    def _detect_workspace_evidence(
        self,
        context,
        files
    ) -> list[str]:

        evidence = set()

        for entry in files:

            path = PurePosixPath(entry.path)

            if path.name.lower() in WORKSPACE_FILES:

                evidence.add(entry.path)

            if path.name.lower() != "package.json":

                continue

            file_content = context.file_contents.get(
                entry.path
            )

            if file_content is None:

                continue

            try:

                data = json.loads(
                    file_content.content
                )

                if (
                    isinstance(data, dict)
                    and data.get("workspaces")
                ):

                    evidence.add(entry.path)

            except (
                ValueError,
                TypeError,
                RecursionError
            ):

                continue

        return sorted(evidence)

    def _build_project_components(
        self,
        context,
        roots,
        framework_result,
        dependency_result,
        infrastructure_paths
    ) -> list[ProjectRoot]:

        root_paths = list(roots)

        root_frameworks = defaultdict(dict)

        root_ecosystems = defaultdict(set)

        root_infrastructure = set()

        for framework in framework_result.frameworks:

            for evidence in framework.evidence:

                owner = self._find_owner_root(
                    evidence.file_path,
                    root_paths
                )

                if owner is not None:

                    root_frameworks[owner][
                        framework.name
                    ] = framework.category

        for dependency in dependency_result.dependencies:

            owner = self._find_owner_root(
                dependency.manifest_path,
                root_paths
            )

            if owner is not None:

                root_ecosystems[owner].add(
                    dependency.ecosystem.value
                )

        for path in infrastructure_paths:

            owner = self._find_owner_root(
                path,
                root_paths
            )

            if owner is not None:

                root_infrastructure.add(owner)

        components = []

        for root, manifests in roots.items():

            frameworks = root_frameworks[root]

            categories = set(
                frameworks.values()
            )

            project_type = self._classify_project_type(
                categories,
                has_infrastructure=(
                    root in root_infrastructure
                ),
                has_library_evidence=(
                    self._has_library_evidence(
                        context,
                        manifests
                    )
                )
            )

            components.append(
                ProjectRoot(
                    path=root,
                    manifests=manifests,
                    ecosystems=sorted(
                        root_ecosystems[root]
                    ),
                    frameworks=sorted(
                        frameworks
                    ),
                    project_type=project_type
                )
            )

        return components

    def _calculate_statistics(
        self,
        files,
        directories,
        ignored_files
    ) -> StructureStatistics:

        counts = defaultdict(int)

        max_depth = 0

        for entry in files:

            path = PurePosixPath(entry.path)

            category = self._classify_file(
                path
            )

            counts[category] += 1

            max_depth = max(
                max_depth,
                len(path.parts) - 1
            )

        return StructureStatistics(
            total_files=len(files),
            total_directories=len(directories),
            source_files=counts["source"],
            test_files=counts["test"],
            documentation_files=counts["documentation"],
            configuration_files=counts["configuration"],
            other_files=counts["other"],
            ignored_files=ignored_files,
            max_depth=max_depth
        )

    def analyze(
        self,
        context: RepositoryContext,
        *,
        framework_result: FrameworkAnalysisResult | None = None,
        dependency_result: DependencyAnalysisResult | None = None
    ) -> StructureAnalysisResult:

        warnings = []

        evidence = []

        files = []

        ignored_files = 0

        for entry in sorted(
            context.tree.entries,
            key=lambda item: item.path
        ):

            if not entry.is_file:

                continue

            path = PurePosixPath(entry.path)

            if self._is_ignored(path):

                ignored_files += 1

                continue

            files.append(entry)

        if framework_result is None:

            framework_result = (
                self.framework_analyzer.analyze(
                    context
                )
            )

        if dependency_result is None:

            dependency_result = (
                self.dependency_analyzer.analyze(
                    context
                )
            )

        directories = self._classify_directories(
            files
        )

        roots = self._detect_project_roots(
            files
        )

        infrastructure_paths = [
            entry.path
            for entry in files
            if PurePosixPath(
                entry.path
            ).suffix.lower() == ".tf"
        ]

        has_infrastructure = bool(
            infrastructure_paths
            or any(
                directory.role == "infrastructure"
                for directory in directories
            )
        )

        workspace_evidence = (
            self._detect_workspace_evidence(
                context,
                files
            )
        )

        components = self._build_project_components(
            context,
            roots,
            framework_result,
            dependency_result,
            infrastructure_paths
        )

        categories = {
            framework.category
            for framework in framework_result.frameworks
        }

        project_type = self._classify_project_type(
            categories,
            has_infrastructure=has_infrastructure,
            has_library_evidence=any(
                component.project_type == ProjectType.LIBRARY
                for component in components
            )
        )

        if len(roots) > 1 and workspace_evidence:

            organization = (
                RepositoryOrganization.MONOREPO
            )

        elif len(roots) > 1:

            organization = (
                RepositoryOrganization.MULTI_PROJECT
            )

        elif len(roots) == 1:

            organization = (
                RepositoryOrganization.SINGLE_PROJECT
            )

        else:

            organization = (
                RepositoryOrganization.UNKNOWN
            )

        for component in components:

            for manifest in component.manifests:

                evidence.append(
                    StructureEvidence(
                        category="project_root",
                        path=manifest,
                        detail=(
                            f"Project root: {component.path}"
                        )
                    )
                )

        for path in workspace_evidence:

            evidence.append(
                StructureEvidence(
                    category="workspace",
                    path=path,
                    detail="Workspace configuration detected"
                )
            )

        for framework in framework_result.frameworks:

            for item in framework.evidence:

                evidence.append(
                    StructureEvidence(
                        category="framework",
                        path=item.file_path,
                        detail=(
                            f"{framework.name}: "
                            f"{framework.category}"
                        )
                    )
                )

        for path in infrastructure_paths:

            evidence.append(
                StructureEvidence(
                    category="infrastructure",
                    path=path,
                    detail="Terraform configuration detected"
                )
            )

        if context.tree.truncated:

            warnings.append(
                AnalysisWarning(
                    code="TREE_TRUNCATED",
                    message=(
                        "Project structure is based on "
                        "an incomplete repository tree"
                    )
                )
            )

        if framework_result.status != AnalysisStatus.SUCCESS:

            warnings.append(
                AnalysisWarning(
                    code="INCOMPLETE_FRAMEWORK_ANALYSIS",
                    message=(
                        "Framework evidence may be incomplete"
                    )
                )
            )

        if dependency_result.status != AnalysisStatus.SUCCESS:

            warnings.append(
                AnalysisWarning(
                    code="INCOMPLETE_DEPENDENCY_ANALYSIS",
                    message=(
                        "Dependency evidence may be incomplete"
                    )
                )
            )

        statistics = self._calculate_statistics(
            files,
            directories,
            ignored_files
        )

        return StructureAnalysisResult(
            analyzer_name=self.name,
            status=(
                AnalysisStatus.PARTIAL
                if warnings
                else AnalysisStatus.SUCCESS
            ),
            warnings=warnings,
            project_type=project_type,
            organization=organization,
            project_roots=components,
            directories=directories,
            evidence=sorted(
                evidence,
                key=lambda item: (
                    item.category,
                    item.path,
                    item.detail
                )
            ),
            statistics=statistics,
            has_tests=statistics.test_files > 0,
            has_documentation=(
                statistics.documentation_files > 0
            ),
            has_infrastructure=has_infrastructure,
            tree_truncated=context.tree.truncated
        )

