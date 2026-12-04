from app.core.architecture_policy import (
    DIRECT_CIRCULAR_DEPENDENCY_RULE_ID,
    MULTI_MODULE_CIRCULAR_DEPENDENCY_RULE_ID,
    MAX_CYCLE_RELATED_LOCATIONS,
)

from app.schemas.architecture import (
    ArchitectureFinding,
    ArchitectureMetadata,
    CircularDependencyComponent,
    CircularDependencyType,
)

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence,
    FindingLocation,
    FindingEvidence,
)


class CircularDependencyRules:

    def create_finding(
        self,
        component: CircularDependencyComponent,
    ) -> ArchitectureFinding:

        direct = (
            component.cycle_type
            == CircularDependencyType.DIRECT
        )

        rule_id = (
            DIRECT_CIRCULAR_DEPENDENCY_RULE_ID
            if direct
            else MULTI_MODULE_CIRCULAR_DEPENDENCY_RULE_ID
        )

        severity = (
            FindingSeverity.MEDIUM
            if direct
            else FindingSeverity.HIGH
        )

        title = (
            "Direct circular dependency"
            if direct
            else "Multi-module circular dependency"
        )

        first_edge = (
            component.evidence_edges[0]
            if component.evidence_edges
            else None
        )

        primary_path = (
            first_edge.source_path
            if first_edge
            else component.modules[0]
        )

        primary_line = (
            first_edge.import_line
            if first_edge
            else 1
        )

        related_locations = []

        for module in component.modules:

            if module == primary_path:
                continue

            related_locations.append(
                FindingLocation(
                    file_path=module,
                    start_line=1,
                )
            )

            if (
                len(related_locations)
                >= MAX_CYCLE_RELATED_LOCATIONS
            ):
                break

        evidence = [
            FindingEvidence(
                description=(
                    "Modules belong to the same strongly "
                    "connected dependency component."
                ),
                metric_name="component_module_count",
                observed_value=component.module_count,
            ),
            FindingEvidence(
                description=(
                    "Resolved internal dependencies within "
                    "the circular component."
                ),
                metric_name="component_internal_edges",
                observed_value=component.internal_edge_count,
            ),
        ]

        recommendation = (
            "Review the mutual dependency between the modules. "
            "Consider extracting shared contracts, moving shared "
            "logic into an independent module, or introducing "
            "dependency inversion. Verify import behavior and "
            "run regression tests after restructuring."
        )

        return ArchitectureFinding(
            rule_id=rule_id,
            rule_version="1.0.0",
            title=title,

            category=FindingCategory.ARCHITECTURE,
            finding_type=FindingType.CIRCULAR_DEPENDENCY,

            severity=severity,
            confidence=FindingConfidence.MEDIUM,

            description=(
                f"A circular dependency component contains "
                f"{component.module_count} modules and "
                f"{component.internal_edge_count} internal "
                "dependency edges. These modules are mutually "
                "reachable in the static dependency graph."
            ),

            location=FindingLocation(
                file_path=primary_path,
                start_line=primary_line,
                symbol=component.component_id,
            ),

            related_locations=related_locations,
            evidence=evidence,
            recommendation=recommendation,

            architecture=ArchitectureMetadata(),
        )