import hashlib
import json

from collections import defaultdict

from app.core.architecture_policy import (
    MIN_CIRCULAR_COMPONENT_SIZE,
    MAX_CYCLE_EVIDENCE_EDGES,
)

from app.metrics.layer_dependency_analysis import (
    LayerDependencyAnalyzer,
)

from app.schemas.architecture import (
    InternalDependencyEdge,
    CircularDependencyComponent,
    CircularDependencyType,
)


class CircularDependencyEngine:

    @staticmethod
    def build_graphs(
        module_paths: list[str],
        dependency_edges: list[InternalDependencyEdge],
    ):
        modules = set(module_paths)

        graph = {
            path: set()
            for path in modules
        }

        reverse_graph = {
            path: set()
            for path in modules
        }

        for edge in dependency_edges:
            source = edge.source_path
            target = edge.target_path

            if source == target:
                continue

            if source not in modules or target not in modules:
                continue

            graph[source].add(target)
            reverse_graph[target].add(source)

        return (
            {
                path: sorted(neighbors)
                for path, neighbors in graph.items()
            },
            {
                path: sorted(neighbors)
                for path, neighbors in reverse_graph.items()
            },
        )

    @staticmethod
    def get_finishing_order(
        graph: dict[str, list[str]],
    ) -> list[str]:

        visited = set()
        finishing_order = []

        for root in sorted(graph):

            if root in visited:
                continue

            visited.add(root)

            stack = [
                (root, iter(graph[root]))
            ]

            while stack:
                node, neighbors = stack[-1]

                try:
                    neighbor = next(neighbors)

                except StopIteration:
                    stack.pop()
                    finishing_order.append(node)
                    continue

                if neighbor not in visited:
                    visited.add(neighbor)

                    stack.append(
                        (
                            neighbor,
                            iter(graph[neighbor]),
                        )
                    )

        return finishing_order

    @staticmethod
    def collect_components(
        reverse_graph: dict[str, list[str]],
        finishing_order: list[str],
    ) -> list[list[str]]:

        visited = set()
        components = []

        for root in reversed(finishing_order):

            if root in visited:
                continue

            component = []
            stack = [root]

            visited.add(root)

            while stack:
                node = stack.pop()
                component.append(node)

                for neighbor in reverse_graph[node]:

                    if neighbor not in visited:
                        visited.add(neighbor)
                        stack.append(neighbor)

            if len(component) >= MIN_CIRCULAR_COMPONENT_SIZE:
                components.append(sorted(component))

        return sorted(
            components,
            key=lambda component: (
                -len(component),
                component,
            ),
        )

    @staticmethod
    def create_component_id(
        modules: list[str],
    ) -> str:

        payload = json.dumps(
            sorted(set(modules)),
            ensure_ascii=True,
            separators=(",", ":"),
        )

        return hashlib.sha256(
            payload.encode("utf-8")
        ).hexdigest()

    def analyze(
        self,
        module_paths: list[str],
        dependency_edges: list[InternalDependencyEdge],
    ) -> list[CircularDependencyComponent]:

        edges = LayerDependencyAnalyzer.deduplicate_edges(
            dependency_edges
        )

        graph, reverse_graph = self.build_graphs(
            module_paths,
            edges,
        )

        finishing_order = self.get_finishing_order(
            graph
        )

        components = self.collect_components(
            reverse_graph,
            finishing_order,
        )

        component_index = {}

        for index, modules in enumerate(components):
            for module in modules:
                component_index[module] = index

        internal_edges = defaultdict(list)

        for edge in edges:
            source_index = component_index.get(
                edge.source_path
            )

            target_index = component_index.get(
                edge.target_path
            )

            if (
                source_index is not None
                and source_index == target_index
                and edge.source_path != edge.target_path
            ):
                internal_edges[source_index].append(edge)

        results = []

        for index, modules in enumerate(components):

            component_edges = internal_edges[index]

            cycle_type = (
                CircularDependencyType.DIRECT
                if len(modules) == 2
                else CircularDependencyType.MULTI_MODULE
            )

            evidence = component_edges[
                :MAX_CYCLE_EVIDENCE_EDGES
            ]

            results.append(
                CircularDependencyComponent(
                    component_id=self.create_component_id(
                        modules
                    ),
                    cycle_type=cycle_type,
                    modules=modules,
                    internal_edge_count=len(component_edges),
                    evidence_edges=evidence,
                    evidence_truncated=(
                        len(evidence) < len(component_edges)
                    ),
                )
            )

        return results