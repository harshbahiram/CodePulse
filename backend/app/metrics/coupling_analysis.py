from collections import defaultdict

from app.schemas.architecture import (
    InternalDependencyEdge,
    ModuleCouplingMetrics,
)


class CouplingAnalyzer:

    @staticmethod
    def calculate_instability(
        afferent: int,
        efferent: int,
    ) -> float | None:
        if afferent < 0 or efferent < 0:
            raise ValueError("Coupling cannot be negative")

        total = afferent + efferent

        if total == 0:
            return None

        return round(efferent / total, 4)

    def analyze(
        self,
        module_paths: list[str],
        dependency_edges: list[InternalDependencyEdge],
    ) -> dict[str, ModuleCouplingMetrics]:

        incoming = defaultdict(set)
        outgoing = defaultdict(set)

        known_modules = set(module_paths)

        for edge in dependency_edges:
            source = edge.source_path
            target = edge.target_path

            if source == target:
                continue

            if (
                source not in known_modules
                or target not in known_modules
            ):
                continue

            outgoing[source].add(target)
            incoming[target].add(source)

        results = {}

        for path in sorted(known_modules):
            incoming_modules = sorted(incoming[path])
            outgoing_modules = sorted(outgoing[path])

            afferent = len(incoming_modules)
            efferent = len(outgoing_modules)

            results[path] = ModuleCouplingMetrics(
                file_path=path,
                afferent_coupling=afferent,
                efferent_coupling=efferent,
                instability=self.calculate_instability(
                    afferent,
                    efferent,
                ),
                incoming_modules=incoming_modules,
                outgoing_modules=outgoing_modules,
            )

        return results