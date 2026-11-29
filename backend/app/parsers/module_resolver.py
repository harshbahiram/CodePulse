import sys

from collections import defaultdict
from pathlib import PurePosixPath

from app.core.graph_policy import (
    SOURCE_ROOT_NAMES
)

from app.schemas.python_symbols import (
    ImportSymbol
)

from app.schemas.dependency_graph import (
    ModuleNode,
    ImportCategory,
    ImportResolution
)


class PythonModuleResolver:

    def __init__(self):

        self.nodes = {}

        self.module_index = defaultdict(set)

        self.root_packages = set()

    def _module_names(
        self,
        path: str
    ) -> list[str]:

        file_path = PurePosixPath(path)

        parts = list(file_path.parts)

        parts[-1] = file_path.stem

        if parts[-1] == "__init__":

            parts.pop()

        if not parts:

            return []

        candidates = [parts]

        for index, part in enumerate(parts[:-1]):

            if part.lower() in SOURCE_ROOT_NAMES:

                candidates.append(
                    parts[index + 1:]
                )

        names = []

        for candidate in candidates:

            if candidate and all(
                part.isidentifier()
                for part in candidate
            ):

                name = ".".join(candidate)

                if name not in names:

                    names.append(name)

        return names

    def build_index(
        self,
        paths: list[str]
    ) -> list[ModuleNode]:

        self.nodes.clear()

        self.module_index.clear()

        self.root_packages.clear()

        for path in sorted(set(paths)):

            names = self._module_names(path)

            file_path = PurePosixPath(path)

            node = ModuleNode(
                path=path,

                module_name=(
                    names[-1]
                    if names
                    else ""
                ),

                aliases=sorted(names),

                is_package=(
                    file_path.stem == "__init__"
                )
            )

            self.nodes[path] = node

            for name in names:

                self.module_index[name].add(path)

                self.root_packages.add(
                    name.split(".")[0]
                )

        return list(self.nodes.values())

    def _relative_module_names(
        self,
        source: ModuleNode,
        symbol: ImportSymbol
    ) -> list[str]:

        names = set()

        for alias in source.aliases:

            parts = alias.split(".")

            if not source.is_package:

                parts = parts[:-1]

            if not parts:

                continue

            levels_up = (
                symbol.relative_level - 1
            )

            if levels_up >= len(parts):

                continue

            if levels_up:

                parts = parts[:-levels_up]

            if symbol.module:

                parts.extend(
                    symbol.module.split(".")
                )

            names.add(".".join(parts))

        return sorted(names)

    def _find_candidates(
        self,
        base_names: list[str],
        symbol: ImportSymbol
    ) -> set[str]:

        candidates = set()

        for base in base_names:

            if not base:

                continue

            if (
                symbol.is_from_import
                and symbol.imported_name
                and not symbol.is_star_import
            ):

                child = (
                    f"{base}.{symbol.imported_name}"
                )

                child_matches = self.module_index.get(
                    child,
                    set()
                )

                if child_matches:

                    candidates.update(
                        child_matches
                    )

                    continue

            candidates.update(
                self.module_index.get(
                    base,
                    set()
                )
            )

        return candidates

    def resolve(
        self,
        source_path: str,
        symbol: ImportSymbol
    ) -> ImportResolution:

        source = self.nodes.get(source_path)

        base_names = []

        if symbol.relative_level:

            if source is not None:

                base_names = (
                    self._relative_module_names(
                        source,
                        symbol
                    )
                )

        elif symbol.module:

            base_names = [symbol.module]

        candidates = self._find_candidates(
            base_names,
            symbol
        )

        target_path = None

        if len(candidates) == 1:

            category = ImportCategory.INTERNAL

            target_path = next(iter(candidates))

        elif len(candidates) > 1:

            category = ImportCategory.AMBIGUOUS

        elif symbol.relative_level:

            category = ImportCategory.UNRESOLVED

        elif symbol.module:

            root = symbol.module.split(".")[0]

            if root in self.root_packages:

                category = ImportCategory.UNRESOLVED

            elif root in sys.stdlib_module_names:

                category = ImportCategory.STANDARD_LIBRARY

            else:

                category = ImportCategory.EXTERNAL

        else:

            category = ImportCategory.UNRESOLVED

        return ImportResolution(
            source_path=source_path,

            module=symbol.module,

            imported_name=symbol.imported_name,

            relative_level=symbol.relative_level,

            line_number=symbol.line_number,

            category=category,

            target_path=target_path,

            candidates=sorted(candidates)
        )

