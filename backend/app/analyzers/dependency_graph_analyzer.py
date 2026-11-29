from collections import Counter, defaultdict
from pathlib import PurePosixPath

from app.analyzers.base import BaseAnalyzer

from app.analyzers.python_symbol_analyzer import (
    PythonSymbolAnalyzer
)

from app.parsers.module_resolver import (
    PythonModuleResolver
)

from app.core.file_policy import (
    IGNORED_DIRECTORIES
)

from app.core.graph_policy import (
    PYTHON_EXTENSIONS,
    MAX_GRAPH_NODES,
    MAX_GRAPH_EDGES,
    MAX_IMPORT_RESOLUTIONS
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus,
    AnalysisWarning
)

from app.schemas.python_symbols import (
    PythonSymbolAnalysisResult
)

from app.schemas.dependency_graph import (
    ImportCategory,
    ModuleNode,
    DependencyEdge,
    CircularDependency,
    DependencyGraphStatistics,
    DependencyGraphAnalysisResult
)


class DependencyGraphAnalyzer(
    BaseAnalyzer[DependencyGraphAnalysisResult]
):

    def __init__(self):

        self.symbol_analyzer = PythonSymbolAnalyzer()

    @property
    def name(self) -> str:

        return "dependency_graph_analyzer"

    def _collect_paths(
        self,
        context: RepositoryContext
    ) -> list[str]:

        paths = []

        for entry in context.tree.entries:

            if not entry.is_file:

                continue

            path = PurePosixPath(entry.path)

            if any(
                part.lower() in IGNORED_DIRECTORIES
                for part in path.parts[:-1]
            ):

                continue

            if path.suffix.lower() not in PYTHON_EXTENSIONS:

                continue

            paths.append(entry.path)

        return sorted(set(paths))

    def _calculate_degrees(
        self,
        nodes: list[ModuleNode],
        edges: list[DependencyEdge]
    ):

        incoming = Counter()

        outgoing = Counter()

        for edge in edges:

            outgoing[edge.source_path] += 1

            incoming[edge.target_path] += 1

        for node in nodes:

            node.incoming_count = incoming[node.path]

            node.outgoing_count = outgoing[node.path]

    def _build_adjacency(
        self,
        nodes: list[ModuleNode],
        edges: list[DependencyEdge]
    ):

        graph = {
            node.path: []
            for node in nodes
        }

        reverse_graph = {
            node.path: []
            for node in nodes
        }

        for edge in edges:

            graph[edge.source_path].append(
                edge.target_path
            )

            reverse_graph[edge.target_path].append(
                edge.source_path
            )

        for neighbors in graph.values():

            neighbors.sort()

        for neighbors in reverse_graph.values():

            neighbors.sort()

        return graph, reverse_graph

    def _finishing_order(
        self,
        graph: dict[str, list[str]]
    ) -> list[str]:

        visited = set()

        order = []

        for start in sorted(graph):

            if start in visited:

                continue

            visited.add(start)

            stack = [
                (start, iter(graph[start]))
            ]

            while stack:

                node, neighbors = stack[-1]

                neighbor = next(
                    neighbors,
                    None
                )

                if neighbor is None:

                    order.append(node)

                    stack.pop()

                    continue

                if neighbor not in visited:

                    visited.add(neighbor)

                    stack.append(
                        (
                            neighbor,
                            iter(graph[neighbor])
                        )
                    )

        return order

    def _find_circular_dependencies(
        self,
        nodes: list[ModuleNode],
        edges: list[DependencyEdge]
    ) -> list[CircularDependency]:

        graph, reverse_graph = (
            self._build_adjacency(
                nodes,
                edges
            )
        )

        order = self._finishing_order(graph)

        visited = set()

        circular_groups = []

        for start in reversed(order):

            if start in visited:

                continue

            component = []

            stack = [start]

            visited.add(start)

            while stack:

                node = stack.pop()

                component.append(node)

                for neighbor in reverse_graph[node]:

                    if neighbor not in visited:

                        visited.add(neighbor)

                        stack.append(neighbor)

            has_self_loop = (
                len(component) == 1
                and start in graph[start]
            )

            if len(component) > 1 or has_self_loop:

                circular_groups.append(
                    CircularDependency(
                        modules=sorted(component)
                    )
                )

        return sorted(
            circular_groups,
            key=lambda group: group.modules
        )

    def _calculate_statistics(
        self,
        nodes,
        edges,
        resolutions,
        circular_groups
    ) -> DependencyGraphStatistics:

        categories = Counter(
            item.category
            for item in resolutions
        )

        return DependencyGraphStatistics(
            total_nodes=len(nodes),

            analyzed_nodes=sum(
                node.analyzed
                for node in nodes
            ),

            total_edges=len(edges),

            total_imports=len(resolutions),

            internal_imports=categories[
                ImportCategory.INTERNAL
            ],

            standard_library_imports=categories[
                ImportCategory.STANDARD_LIBRARY
            ],

            external_imports=categories[
                ImportCategory.EXTERNAL
            ],

            unresolved_imports=categories[
                ImportCategory.UNRESOLVED
            ],

            ambiguous_imports=categories[
                ImportCategory.AMBIGUOUS
            ],

            circular_groups=len(circular_groups),

            isolated_nodes=sum(
                node.incoming_count == 0
                and node.outgoing_count == 0
                for node in nodes
            ),

            average_outgoing_degree=(
                round(len(edges) / len(nodes), 2)
                if nodes
                else 0
            ),

            max_incoming_degree=max(
                (
                    node.incoming_count
                    for node in nodes
                ),
                default=0
            ),

            max_outgoing_degree=max(
                (
                    node.outgoing_count
                    for node in nodes
                ),
                default=0
            )
        )

    def analyze_symbols(
        self,
        context: RepositoryContext,
        symbol_report: PythonSymbolAnalysisResult
    ) -> DependencyGraphAnalysisResult:

        warnings = list(symbol_report.warnings)

        paths = self._collect_paths(context)

        graph_truncated = (
            len(paths) > MAX_GRAPH_NODES
        )

        resolver = PythonModuleResolver()

        nodes = resolver.build_index(
            paths[:MAX_GRAPH_NODES]
        )

        resolutions = []

        edge_lines = defaultdict(list)

        import_limit_reached = False

        for file in sorted(
            symbol_report.files,
            key=lambda item: item.path
        ):

            node = resolver.nodes.get(file.path)

            if node is None:

                continue

            node.analyzed = True

            for symbol in file.imports:

                if len(resolutions) >= MAX_IMPORT_RESOLUTIONS:

                    graph_truncated = True

                    import_limit_reached = True

                    break

                resolution = resolver.resolve(
                    file.path,
                    symbol
                )

                resolutions.append(resolution)

                if resolution.category != ImportCategory.INTERNAL:

                    continue

                key = (
                    file.path,
                    resolution.target_path
                )

                if (
                    key not in edge_lines
                    and len(edge_lines) >= MAX_GRAPH_EDGES
                ):

                    graph_truncated = True

                    continue

                edge_lines[key].append(
                    symbol.line_number
                )

            if import_limit_reached:

                break

        edges = [
            DependencyEdge(
                source_path=source,

                target_path=target,

                import_count=len(lines),

                line_numbers=sorted(set(lines))
            )

            for (source, target), lines
            in sorted(edge_lines.items())
        ]

        self._calculate_degrees(
            nodes,
            edges
        )

        circular_groups = (
            self._find_circular_dependencies(
                nodes,
                edges
            )
        )

        statistics = self._calculate_statistics(
            nodes,
            edges,
            resolutions,
            circular_groups
        )

        if graph_truncated:

            warnings.append(
                AnalysisWarning(
                    code="DEPENDENCY_GRAPH_LIMIT_REACHED",

                    message=(
                        "Dependency graph processing "
                        "limit reached"
                    )
                )
            )

        if statistics.ambiguous_imports:

            warnings.append(
                AnalysisWarning(
                    code="AMBIGUOUS_IMPORTS",

                    message=(
                        f"{statistics.ambiguous_imports} "
                        "imports have multiple possible targets"
                    )
                )
            )

        if statistics.unresolved_imports:

            warnings.append(
                AnalysisWarning(
                    code="UNRESOLVED_IMPORTS",

                    message=(
                        f"{statistics.unresolved_imports} "
                        "imports could not be resolved"
                    )
                )
            )

        if context.tree.truncated:

            warnings.append(
                AnalysisWarning(
                    code="GRAPH_TREE_TRUNCATED",

                    message=(
                        "Dependency graph is based on "
                        "an incomplete repository tree"
                    )
                )
            )

        if statistics.analyzed_nodes < statistics.total_nodes:

            warnings.append(
                AnalysisWarning(
                    code="INCOMPLETE_MODULE_COVERAGE",

                    message=(
                        "Some indexed modules have not "
                        "been analyzed"
                    )
                )
            )

        return DependencyGraphAnalysisResult(
            analyzer_name=self.name,

            status=(
                AnalysisStatus.PARTIAL
                if (
                    warnings
                    or symbol_report.status
                    != AnalysisStatus.SUCCESS
                )
                else AnalysisStatus.SUCCESS
            ),

            warnings=warnings,

            nodes=nodes,

            edges=edges,

            imports=resolutions,

            circular_dependencies=circular_groups,

            statistics=statistics,

            tree_truncated=context.tree.truncated,

            graph_truncated=graph_truncated
        )

    def analyze(
        self,
        context: RepositoryContext
    ) -> DependencyGraphAnalysisResult:

        symbol_report = (
            self.symbol_analyzer.analyze(context)
        )

        return self.analyze_symbols(
            context,
            symbol_report
        )

