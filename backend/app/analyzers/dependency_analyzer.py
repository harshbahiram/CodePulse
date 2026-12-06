import json
import re
import tomllib
from defusedxml import ElementTree as ET

from collections import Counter
from pathlib import PurePosixPath

from packaging.requirements import (
    Requirement,
    InvalidRequirement
)

from packaging.utils import canonicalize_name

from app.analyzers.base import BaseAnalyzer

from app.core.file_policy import IGNORED_DIRECTORIES

from app.core.dependency_policy import (
    detect_manifest_type,
    NPM_DEPENDENCY_SECTIONS,
    MAVEN_SCOPE_MAPPING,
    DEVELOPMENT_GROUPS
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus,
    AnalysisWarning
)

from app.schemas.dependency import (
    Dependency,
    DependencyEcosystem,
    DependencyScope,
    ManifestAnalysis,
    DependencyAnalysisResult
)


class DependencyAnalyzer(
    BaseAnalyzer[DependencyAnalysisResult]
):

    @property
    def name(self) -> str:

        return "dependency_analyzer"

    def _warn(
        self,
        warnings,
        code,
        message,
        path
    ):

        warnings.append(
            AnalysisWarning(
                code=code,
                message=message,
                file_path=path
            )
        )

    def _group_scope(
        self,
        group: str
    ) -> DependencyScope:

        if group.lower() in DEVELOPMENT_GROUPS:

            return DependencyScope.DEVELOPMENT

        return DependencyScope.OPTIONAL

    def _safe_version(
        self,
        value
    ) -> tuple[str | None, bool]:

        if not isinstance(value, str):

            raise ValueError(
                "Dependency version must be a string"
            )

        value = value.strip()

        if not value:

            return None, False

        if (
            "://" in value
            or "@" in value
            or "/" in value
            or "\\" in value
            or value.startswith((
                "git+",
                "git:",
                "file:",
                "link:",
                "workspace:",
                "github:",
                "gitlab:",
                "bitbucket:",
                "ssh:",
                "npm:",
                "."
            ))
        ):

            return None, True

        return value, False

    def _parse_python_requirement(
        self,
        declaration,
        path,
        scope,
        dependencies,
        warnings,
        group=None
    ):

        if not isinstance(declaration, str):

            self._warn(
                warnings,
                "INVALID_REQUIREMENT",
                "Dependency declaration is not a string",
                path
            )

            return

        try:

            requirement = Requirement(declaration)

        except InvalidRequirement:

            self._warn(
                warnings,
                "INVALID_REQUIREMENT",
                "Unable to parse Python dependency",
                path
            )

            return

        dependencies.append(
            Dependency(
                name=canonicalize_name(
                    requirement.name
                ),
                ecosystem=DependencyEcosystem.PYPI,
                version_constraint=(
                    str(requirement.specifier) or None
                ),
                scope=scope,
                manifest_path=path,
                group=group,
                extras=sorted(requirement.extras),
                marker=(
                    str(requirement.marker)
                    if requirement.marker
                    else None
                ),
                is_direct_reference=(
                    requirement.url is not None
                )
            )
        )

    def _parse_requirements(
        self,
        content,
        path,
        dependencies,
        warnings
    ):

        filename = PurePosixPath(path).name.lower()

        scope = (
            DependencyScope.DEVELOPMENT
            if any(
                token in filename
                for token in ("dev", "test", "lint")
            )
            else DependencyScope.RUNTIME
        )

        for line in content.splitlines():

            line = line.strip()

            if not line or line.startswith("#"):

                continue

            line = re.split(
                r"\s+#",
                line,
                maxsplit=1
            )[0].strip()

            if line.startswith("-") or line.endswith("\\"):

                self._warn(
                    warnings,
                    "UNSUPPORTED_REQUIREMENT_DIRECTIVE",
                    "Requirement directive was not resolved",
                    path
                )

                continue

            self._parse_python_requirement(
                line,
                path,
                scope,
                dependencies,
                warnings
            )

    def _parse_python_table(
        self,
        table,
        path,
        scope,
        dependencies,
        warnings,
        group=None,
        skip_python=False
    ):

        if not isinstance(table, dict):

            raise ValueError(
                "Expected dependency table"
            )

        for name, value in table.items():

            if skip_python and name.lower() == "python":

                continue

            extras = []

            marker = None

            direct_reference = False

            if isinstance(value, dict):

                extras = value.get("extras", [])

                if not isinstance(extras, list):

                    raise ValueError(
                        "Invalid dependency extras"
                    )

                marker = value.get("markers")

                direct_reference = any(
                    key in value
                    for key in (
                        "git",
                        "url",
                        "path",
                        "file"
                    )
                )

                value = value.get("version")

            if value is None:

                version = None

            else:

                version, reference = self._safe_version(
                    value
                )

                direct_reference = (
                    direct_reference or reference
                )

            dependencies.append(
                Dependency(
                    name=canonicalize_name(
                        name,
                        validate=True
                    ),
                    ecosystem=DependencyEcosystem.PYPI,
                    version_constraint=(
                        None if direct_reference else version
                    ),
                    scope=scope,
                    manifest_path=path,
                    group=group,
                    extras=sorted(extras),
                    marker=marker,
                    is_direct_reference=direct_reference
                )
            )

    def _parse_pyproject(
        self,
        content,
        path,
        dependencies,
        warnings
    ):

        data = tomllib.loads(content)

        project = data.get("project", {})

        runtime = project.get("dependencies", [])

        if not isinstance(runtime, list):

            raise ValueError(
                "Invalid project dependencies"
            )

        for declaration in runtime:

            self._parse_python_requirement(
                declaration,
                path,
                DependencyScope.RUNTIME,
                dependencies,
                warnings
            )

        optional = project.get(
            "optional-dependencies",
            {}
        )

        for group, declarations in optional.items():

            if not isinstance(declarations, list):

                raise ValueError(
                    "Invalid optional dependency group"
                )

            for declaration in declarations:

                self._parse_python_requirement(
                    declaration,
                    path,
                    DependencyScope.OPTIONAL,
                    dependencies,
                    warnings,
                    group=group
                )

        # PEP 735 dependency groups

        for group, declarations in data.get(
            "dependency-groups",
            {}
        ).items():

            if not isinstance(declarations, list):

                raise ValueError(
                    "Invalid dependency group"
                )

            for declaration in declarations:

                if isinstance(declaration, dict):

                    self._warn(
                        warnings,
                        "UNRESOLVED_DEPENDENCY_GROUP",
                        "Dependency group reference was not resolved",
                        path
                    )

                    continue

                self._parse_python_requirement(
                    declaration,
                    path,
                    self._group_scope(group),
                    dependencies,
                    warnings,
                    group=group
                )

        # Poetry dependencies

        poetry = data.get(
            "tool", {}
        ).get("poetry", {})

        self._parse_python_table(
            poetry.get("dependencies", {}),
            path,
            DependencyScope.RUNTIME,
            dependencies,
            warnings,
            skip_python=True
        )

        self._parse_python_table(
            poetry.get("dev-dependencies", {}),
            path,
            DependencyScope.DEVELOPMENT,
            dependencies,
            warnings
        )

        for group, configuration in poetry.get(
            "group", {}
        ).items():

            self._parse_python_table(
                configuration.get("dependencies", {}),
                path,
                self._group_scope(group),
                dependencies,
                warnings,
                group=group
            )

        # Build dependencies

        build_system = data.get("build-system", {})

        for declaration in build_system.get(
            "requires", []
        ):

            self._parse_python_requirement(
                declaration,
                path,
                DependencyScope.BUILD,
                dependencies,
                warnings
            )

        if "dependencies" in project.get("dynamic", []):

            self._warn(
                warnings,
                "DYNAMIC_DEPENDENCIES",
                "Dynamic dependencies were not resolved",
                path
            )

    def _parse_pipfile(
        self,
        content,
        path,
        dependencies,
        warnings
    ):

        data = tomllib.loads(content)

        self._parse_python_table(
            data.get("packages", {}),
            path,
            DependencyScope.RUNTIME,
            dependencies,
            warnings
        )

        self._parse_python_table(
            data.get("dev-packages", {}),
            path,
            DependencyScope.DEVELOPMENT,
            dependencies,
            warnings
        )

    def _parse_package_json(
        self,
        content,
        path,
        dependencies,
        warnings
    ):

        data = json.loads(content)

        if not isinstance(data, dict):

            raise ValueError(
                "package.json must contain an object"
            )

        for section, scope in (
            NPM_DEPENDENCY_SECTIONS.items()
        ):

            packages = data.get(section, {})

            if not isinstance(packages, dict):

                raise ValueError(
                    "Invalid npm dependency section"
                )

            for name, constraint in packages.items():

                if not name.strip():

                    raise ValueError(
                        "Invalid npm package name"
                    )

                version, reference = self._safe_version(
                    constraint
                )

                dependencies.append(
                    Dependency(
                        name=name,
                        ecosystem=DependencyEcosystem.NPM,
                        version_constraint=version,
                        scope=DependencyScope(scope),
                        manifest_path=path,
                        is_direct_reference=reference
                    )
                )

    def _parse_maven(
        self,
        content,
        path,
        dependencies,
        warnings
    ):

        if re.search(
            r"<!\s*(DOCTYPE|ENTITY)",
            content,
            flags=re.IGNORECASE
        ):

            raise ValueError(
                "Unsupported XML declaration"
            )

        root = ET.fromstring(content, forbid_dtd=True)

        if root.tag.split("}")[-1] != "project":

            raise ValueError(
                "Invalid Maven project"
            )

        for element in root.findall(
            "./{*}dependencies/{*}dependency"
        ):

            group = element.findtext(
                "{*}groupId", ""
            ).strip()

            artifact = element.findtext(
                "{*}artifactId", ""
            ).strip()

            if not group or not artifact:

                self._warn(
                    warnings,
                    "INVALID_MAVEN_DEPENDENCY",
                    "Missing Maven dependency coordinates",
                    path
                )

                continue

            version = element.findtext(
                "{*}version"
            )

            reference = False

            if version is not None:

                version, reference = self._safe_version(
                    version
                )

            maven_scope = element.findtext(
                "{*}scope", "compile"
            ).strip()

            scope = MAVEN_SCOPE_MAPPING.get(
                maven_scope,
                "unknown"
            )

            optional = element.findtext(
                "{*}optional", "false"
            ).strip().lower()

            if optional == "true":

                scope = "optional"

            dependencies.append(
                Dependency(
                    name=f"{group}:{artifact}",
                    ecosystem=DependencyEcosystem.MAVEN,
                    version_constraint=version,
                    scope=DependencyScope(scope),
                    manifest_path=path,
                    is_direct_reference=reference
                )
            )

    def _parse_manifest(
        self,
        manifest_type,
        content,
        path,
        dependencies,
        warnings
    ):

        parsers = {
            "requirements": self._parse_requirements,
            "pyproject": self._parse_pyproject,
            "pipfile": self._parse_pipfile,
            "npm": self._parse_package_json,
            "maven": self._parse_maven
        }

        parser = parsers[manifest_type]

        parser(
            content,
            path,
            dependencies,
            warnings
        )

    def analyze(
        self,
        context: RepositoryContext
    ) -> DependencyAnalysisResult:

        dependencies = []

        manifests = []

        warnings = []

        total_manifests = 0

        missing_manifests = 0

        failed_manifests = 0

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

            manifest_type = detect_manifest_type(
                path.name
            )

            if manifest_type is None:

                continue

            total_manifests += 1

            file_content = context.file_contents.get(
                entry.path
            )

            if file_content is None:

                missing_manifests += 1

                self._warn(
                    warnings,
                    "MISSING_MANIFEST_CONTENT",
                    "Manifest content is unavailable",
                    entry.path
                )

                continue

            manifest_dependencies = []

            try:

                self._parse_manifest(
                    manifest_type,
                    file_content.content,
                    entry.path,
                    manifest_dependencies,
                    warnings
                )

            except (
                ValueError,
                TypeError,
                AttributeError,
                RecursionError,
                ET.ParseError
            ):

                failed_manifests += 1

                self._warn(
                    warnings,
                    "MANIFEST_PARSE_ERROR",
                    "Unable to parse dependency manifest",
                    entry.path
                )

                continue

            dependencies.extend(
                manifest_dependencies
            )

            manifests.append(
                ManifestAnalysis(
                    path=entry.path,
                    manifest_type=manifest_type,
                    dependency_count=len(
                        manifest_dependencies
                    )
                )
            )

        dependencies.sort(
            key=lambda item: (
                item.ecosystem.value,
                item.name,
                item.manifest_path,
                item.scope.value,
                item.group or "",
                item.version_constraint or ""
            )
        )

        unique_packages = {
            (
                item.ecosystem.value,
                item.name
            )
            for item in dependencies
        }

        ecosystem_counts = Counter(
            item.ecosystem.value
            for item in dependencies
        )

        scope_counts = Counter(
            item.scope.value
            for item in dependencies
        )

        if context.tree.truncated:

            warnings.append(
                AnalysisWarning(
                    code="TREE_TRUNCATED",
                    message=(
                        "Dependency inventory is based "
                        "on an incomplete repository tree"
                    )
                )
            )

        status = (
            AnalysisStatus.PARTIAL
            if warnings
            else AnalysisStatus.SUCCESS
        )

        return DependencyAnalysisResult(
            analyzer_name=self.name,
            status=status,
            warnings=warnings,
            dependencies=dependencies,
            manifests=manifests,
            total_dependencies=len(dependencies),
            unique_packages=len(unique_packages),
            total_manifests=total_manifests,
            analyzed_manifests=len(manifests),
            missing_manifests=missing_manifests,
            failed_manifests=failed_manifests,
            ecosystem_counts=dict(
                sorted(ecosystem_counts.items())
            ),
            scope_counts=dict(
                sorted(scope_counts.items())
            ),
            tree_truncated=context.tree.truncated
        )

