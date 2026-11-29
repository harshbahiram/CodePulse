import ast
import json
import re
import tomllib

from collections import Counter
from pathlib import PurePosixPath

from app.analyzers.base import BaseAnalyzer

from app.core.file_policy import (
    IGNORED_DIRECTORIES
)

from app.core.entry_point_policy import (
    PYTHON_EXTENSIONS,
    JAVASCRIPT_EXTENSIONS,
    PYTHON_ENTRY_FILENAMES,
    JAVASCRIPT_ENTRY_FILENAMES,
    ENTRY_MANIFESTS,
    NPM_STARTUP_SCRIPTS,
    PYTHON_APPLICATION_CONSTRUCTORS,
    STREAMLIT_UI_FUNCTIONS,
    TEST_DIRECTORIES,
    MAX_AST_NODES,
    MAX_ENTRY_POINTS
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus,
    AnalysisWarning
)

from app.schemas.entry_point import (
    EntryPoint,
    EntryPointType,
    EntryPointConfidence,
    EntryPointAnalysisResult
)


class EntryPointAnalyzer(
    BaseAnalyzer[EntryPointAnalysisResult]
):

    @property
    def name(self) -> str:

        return "entry_point_analyzer"

    def _is_excluded(
        self,
        path: PurePosixPath
    ) -> bool:

        directories = {
            part.lower()
            for part in path.parts[:-1]
        }

        filename = path.name.lower()

        return (
            bool(
                directories.intersection(
                    IGNORED_DIRECTORIES
                )
            )
            or bool(
                directories.intersection(
                    TEST_DIRECTORIES
                )
            )
            or filename.startswith("test_")
            or filename.endswith("_test.py")
            or ".test." in filename
            or ".spec." in filename
        )

    def _is_dockerfile(
        self,
        filename: str
    ) -> bool:

        return (
            filename == "dockerfile"
            or filename.startswith("dockerfile.")
        )

    def _is_candidate(
        self,
        path: PurePosixPath
    ) -> bool:

        if self._is_excluded(path):

            return False

        filename = path.name.lower()

        extension = path.suffix.lower()

        return (
            extension in PYTHON_EXTENSIONS
            or extension in JAVASCRIPT_EXTENSIONS
            or filename in ENTRY_MANIFESTS
            or self._is_dockerfile(filename)
        )

    def _create_entry(
        self,
        path,
        entry_type,
        confidence,
        evidence,
        symbol=None,
        line_number=None,
        verified=True
    ) -> EntryPoint:

        return EntryPoint(
            path=path,
            entry_type=entry_type,
            confidence=confidence,
            evidence=evidence,
            symbol=symbol,
            line_number=line_number,
            content_verified=verified
        )

    def _collect_imports(
        self,
        tree: ast.Module
    ) -> dict[str, str]:

        imports = {}

        for node in tree.body:

            if isinstance(node, ast.Import):

                for alias in node.names:

                    local_name = (
                        alias.asname
                        or alias.name.split(".")[0]
                    )

                    imports[local_name] = (
                        alias.name
                        if alias.asname
                        else alias.name.split(".")[0]
                    )

            elif isinstance(node, ast.ImportFrom):

                if not node.module or node.level:

                    continue

                for alias in node.names:

                    if alias.name == "*":

                        continue

                    local_name = (
                        alias.asname
                        or alias.name
                    )

                    imports[local_name] = (
                        f"{node.module}.{alias.name}"
                    )

        return imports

    def _resolve_name(
        self,
        node,
        imports
    ) -> str | None:

        if isinstance(node, ast.Name):

            return imports.get(node.id)

        if isinstance(node, ast.Attribute):

            parent = self._resolve_name(
                node.value,
                imports
            )

            if parent:

                return f"{parent}.{node.attr}"

        return None

    def _is_main_guard(
        self,
        node
    ) -> bool:

        if not isinstance(node, ast.If):

            return False

        condition = node.test

        if not isinstance(condition, ast.Compare):

            return False

        if (
            len(condition.ops) != 1
            or len(condition.comparators) != 1
            or not isinstance(
                condition.ops[0],
                ast.Eq
            )
        ):

            return False

        left = condition.left

        right = condition.comparators[0]

        def is_name(value):

            return (
                isinstance(value, ast.Name)
                and value.id == "__name__"
            )

        def is_main(value):

            return (
                isinstance(value, ast.Constant)
                and value.value == "__main__"
            )

        return (
            is_name(left) and is_main(right)
        ) or (
            is_main(left) and is_name(right)
        )

    def _parse_python(
        self,
        path,
        content
    ) -> list[EntryPoint]:

        tree = ast.parse(content)

        node_count = sum(
            1 for _ in ast.walk(tree)
        )

        if node_count > MAX_AST_NODES:

            raise ValueError(
                "Python AST exceeds analysis limit"
            )

        imports = self._collect_imports(tree)

        entries = []

        for node in tree.body:

            if self._is_main_guard(node):

                entries.append(
                    self._create_entry(
                        path,
                        EntryPointType.PYTHON_MAIN,
                        EntryPointConfidence.HIGH,
                        "Python main guard detected",
                        symbol="__main__",
                        line_number=node.lineno
                    )
                )

            if not isinstance(
                node,
                (ast.Assign, ast.AnnAssign)
            ):

                continue

            if not isinstance(
                node.value,
                ast.Call
            ):

                continue

            constructor = self._resolve_name(
                node.value.func,
                imports
            )

            entry_type = (
                PYTHON_APPLICATION_CONSTRUCTORS.get(
                    constructor
                )
            )

            if entry_type is None:

                continue

            targets = (
                node.targets
                if isinstance(node, ast.Assign)
                else [node.target]
            )

            for target in targets:

                if not isinstance(target, ast.Name):

                    continue

                entries.append(
                    self._create_entry(
                        path,
                        EntryPointType(entry_type),
                        EntryPointConfidence.HIGH,
                        f"Application constructor: {constructor}",
                        symbol=target.id,
                        line_number=node.lineno
                    )
                )

        for node in ast.walk(tree):

            if not isinstance(node, ast.Call):

                continue

            name = self._resolve_name(
                node.func,
                imports
            )

            if name == (
                "django.core.management."
                "execute_from_command_line"
            ):

                entries.append(
                    self._create_entry(
                        path,
                        EntryPointType.DJANGO_MANAGEMENT,
                        EntryPointConfidence.MEDIUM,
                        "Django management invocation detected",
                        line_number=node.lineno
                    )
                )

            if (
                name
                and name.startswith("streamlit.")
                and name.split(".")[1]
                in STREAMLIT_UI_FUNCTIONS
            ):

                entries.append(
                    self._create_entry(
                        path,
                        EntryPointType.STREAMLIT,
                        EntryPointConfidence.MEDIUM,
                        "Streamlit UI invocation detected",
                        line_number=node.lineno
                    )
                )

                break

        return entries

    def _parse_javascript(
        self,
        path,
        content
    ) -> list[EntryPoint]:

        entries = []

        react_import = re.search(
            r"""['"]react-dom(?:/client)?['"]""",
            content
        )

        if not react_import:

            return entries

        pattern = (
            r"\b(?:ReactDOM\s*\.\s*)?"
            r"createRoot\s*\("
            r"|\bReactDOM\s*\.\s*render\s*\("
        )

        match = re.search(
            pattern,
            content
        )

        if match:

            line_number = (
                content.count(
                    "\n",
                    0,
                    match.start()
                ) + 1
            )

            entries.append(
                self._create_entry(
                    path,
                    EntryPointType.REACT,
                    EntryPointConfidence.MEDIUM,
                    "React rendering pattern detected",
                    line_number=line_number
                )
            )

        return entries

    def _parse_package_json(
        self,
        path,
        content
    ) -> list[EntryPoint]:

        data = json.loads(content)

        if not isinstance(data, dict):

            raise ValueError(
                "Invalid package.json object"
            )

        entries = []

        main = data.get("main")

        if isinstance(main, str) and main.strip():

            entries.append(
                self._create_entry(
                    path,
                    EntryPointType.NODE_MAIN,
                    EntryPointConfidence.HIGH,
                    "Declared Node.js package entry",
                    symbol="main"
                )
            )

        scripts = data.get("scripts", {})

        if not isinstance(scripts, dict):

            raise ValueError(
                "Invalid npm scripts section"
            )

        for name in sorted(
            NPM_STARTUP_SCRIPTS
        ):

            command = scripts.get(name)

            if (
                isinstance(command, str)
                and command.strip()
            ):

                entries.append(
                    self._create_entry(
                        path,
                        EntryPointType.NPM_SCRIPT,
                        EntryPointConfidence.HIGH,
                        "Declared npm startup script",
                        symbol=name
                    )
                )

        return entries

    def _parse_pyproject(
        self,
        path,
        content
    ) -> list[EntryPoint]:

        data = tomllib.loads(content)

        project = data.get("project", {})

        entries = []

        for section in (
            "scripts",
            "gui-scripts"
        ):

            scripts = project.get(
                section,
                {}
            )

            if not isinstance(scripts, dict):

                raise ValueError(
                    "Invalid Python scripts section"
                )

            for name, target in sorted(
                scripts.items()
            ):

                if (
                    isinstance(target, str)
                    and target.strip()
                ):

                    entries.append(
                        self._create_entry(
                            path,
                            EntryPointType.PYTHON_CLI,
                            EntryPointConfidence.HIGH,
                            f"Declared Python {section} entry",
                            symbol=name
                        )
                    )

        return entries

    def _parse_dockerfile(
        self,
        path,
        content
    ) -> list[EntryPoint]:

        entries = []

        continuation = False

        for line_number, line in enumerate(
            content.splitlines(),
            start=1
        ):

            stripped = line.strip()

            if not stripped or stripped.startswith("#"):

                continue

            if continuation:

                continuation = stripped.endswith("\\")

                continue

            continuation = stripped.endswith("\\")

            match = re.match(
                r"^(CMD|ENTRYPOINT)\s+(.+)$",
                stripped,
                flags=re.IGNORECASE
            )

            if not match:

                continue

            instruction = match.group(1).upper()

            entry_type = (
                EntryPointType.DOCKER_CMD
                if instruction == "CMD"
                else EntryPointType.DOCKER_ENTRYPOINT
            )

            entries.append(
                self._create_entry(
                    path,
                    entry_type,
                    EntryPointConfidence.MEDIUM,
                    f"Docker {instruction} instruction detected",
                    symbol=instruction,
                    line_number=line_number
                )
            )

        return entries

    def _detect_conventional(
        self,
        path
    ) -> list[EntryPoint]:

        filename = PurePosixPath(
            path
        ).name.lower()

        if (
            filename not in PYTHON_ENTRY_FILENAMES
            and filename not in JAVASCRIPT_ENTRY_FILENAMES
        ):

            return []

        return [
            self._create_entry(
                path,
                EntryPointType.CONVENTIONAL,
                EntryPointConfidence.LOW,
                "Conventional application entry filename",
                verified=False
            )
        ]

    def _parse_file(
        self,
        path,
        content
    ) -> list[EntryPoint]:

        file_path = PurePosixPath(path)

        filename = file_path.name.lower()

        extension = file_path.suffix.lower()

        if extension in PYTHON_EXTENSIONS:

            return self._parse_python(
                path,
                content
            )

        if extension in JAVASCRIPT_EXTENSIONS:

            return self._parse_javascript(
                path,
                content
            )

        if filename == "package.json":

            return self._parse_package_json(
                path,
                content
            )

        if filename == "pyproject.toml":

            return self._parse_pyproject(
                path,
                content
            )

        if self._is_dockerfile(filename):

            return self._parse_dockerfile(
                path,
                content
            )

        return []

    def analyze(
        self,
        context: RepositoryContext
    ) -> EntryPointAnalysisResult:

        entries = []

        warnings = []

        total_candidates = 0

        analyzed_files = 0

        missing_files = 0

        failed_files = 0

        for entry in sorted(
            context.tree.entries,
            key=lambda item: item.path
        ):

            if not entry.is_file:

                continue

            path = PurePosixPath(entry.path)

            if not self._is_candidate(path):

                continue

            total_candidates += 1

            file_content = context.file_contents.get(
                entry.path
            )

            if file_content is None:

                missing_files += 1

                entries.extend(
                    self._detect_conventional(
                        entry.path
                    )
                )

                continue

            try:

                detected = self._parse_file(
                    entry.path,
                    file_content.content
                )

                analyzed_files += 1

                if not detected:

                    detected = (
                        self._detect_conventional(
                            entry.path
                        )
                    )

                entries.extend(detected)

            except (
                SyntaxError,
                ValueError,
                TypeError,
                AttributeError,
                RecursionError
            ):

                failed_files += 1

                warnings.append(
                    AnalysisWarning(
                        code="ENTRY_POINT_PARSE_ERROR",
                        message=(
                            "Unable to inspect entry point candidate"
                        ),
                        file_path=entry.path
                    )
                )

                entries.extend(
                    self._detect_conventional(
                        entry.path
                    )
                )

        unique_entries = {}

        for entry in entries:

            key = (
                entry.path,
                entry.entry_type.value,
                entry.symbol or "",
                entry.line_number or 0,
                entry.evidence
            )

            unique_entries[key] = entry

        confidence_order = {
            "high": 0,
            "medium": 1,
            "low": 2
        }

        entries = sorted(
            unique_entries.values(),
            key=lambda item: (
                confidence_order[
                    item.confidence.value
                ],
                item.path,
                item.entry_type.value,
                item.symbol or "",
                item.line_number or 0,
                item.evidence
            )
        )

        results_truncated = (
            len(entries) > MAX_ENTRY_POINTS
        )

        entries = entries[:MAX_ENTRY_POINTS]

        if results_truncated:

            warnings.append(
                AnalysisWarning(
                    code="ENTRY_POINT_LIMIT_REACHED",
                    message=(
                        "Entry point output limit reached"
                    )
                )
            )

        if missing_files:

            warnings.append(
                AnalysisWarning(
                    code="MISSING_ENTRY_POINT_CONTENT",
                    message=(
                        f"Content unavailable for "
                        f"{missing_files} candidate files"
                    )
                )
            )

        if context.tree.truncated:

            warnings.append(
                AnalysisWarning(
                    code="TREE_TRUNCATED",
                    message=(
                        "Entry point analysis is based "
                        "on an incomplete repository tree"
                    )
                )
            )

        type_counts = Counter(
            entry.entry_type.value
            for entry in entries
        )

        confidence_counts = Counter(
            entry.confidence.value
            for entry in entries
        )

        return EntryPointAnalysisResult(
            analyzer_name=self.name,
            status=(
                AnalysisStatus.PARTIAL
                if warnings
                else AnalysisStatus.SUCCESS
            ),
            warnings=warnings,
            entry_points=entries,
            total_entry_points=len(entries),
            total_candidate_files=total_candidates,
            analyzed_files=analyzed_files,
            missing_files=missing_files,
            failed_files=failed_files,
            type_counts=dict(
                sorted(type_counts.items())
            ),
            confidence_counts=dict(
                sorted(confidence_counts.items())
            ),
            tree_truncated=context.tree.truncated,
            results_truncated=results_truncated
        )

