from dataclasses import dataclass

from app.core.architecture_policy import (
    HIGH_AFFERENT_COUPLING_THRESHOLD,
    HIGH_EFFERENT_COUPLING_THRESHOLD,
    MIN_COHESION_FUNCTIONS,
    LOW_MODULE_COHESION_THRESHOLD,
    GOD_MODULE_MIN_LINES,
    GOD_MODULE_MIN_FUNCTIONS,
    GOD_MODULE_MIN_CLASSES,
    GOD_MODULE_MIN_SIGNALS,
)

from app.schemas.architecture import (
    ArchitectureFinding,
    ArchitectureMetadata,
    ModuleMetricsDetail,
)

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence,
    FindingLocation,
    FindingEvidence,
)


@dataclass(frozen=True, slots=True)
class ModuleRuleDefinition:
    rule_id: str
    title: str
    finding_type: FindingType
    severity: FindingSeverity
    recommendation: str


class ModuleArchitectureRules:

    @staticmethod
    def has_low_cohesion(
        metrics: ModuleMetricsDetail,
    ) -> bool:

        cohesion = metrics.cohesion

        return (
            cohesion.function_count >= MIN_COHESION_FUNCTIONS
            and not cohesion.analysis_limit_reached
            and cohesion.cohesion is not None
            and cohesion.cohesion
            < LOW_MODULE_COHESION_THRESHOLD
        )

    def get_god_module_signals(
        self,
        metrics: ModuleMetricsDetail,
    ) -> list[str]:

        signals = []

        if metrics.total_lines >= GOD_MODULE_MIN_LINES:
            signals.append("large_module")

        if metrics.function_count >= GOD_MODULE_MIN_FUNCTIONS:
            signals.append("excessive_functions")

        if metrics.class_count >= GOD_MODULE_MIN_CLASSES:
            signals.append("excessive_classes")

        if (
            metrics.coupling.efferent_coupling
            >= HIGH_EFFERENT_COUPLING_THRESHOLD
        ):
            signals.append("high_outgoing_coupling")

        if self.has_low_cohesion(metrics):
            signals.append("low_cohesion")

        return signals

    @staticmethod
    def create_finding(
        definition: ModuleRuleDefinition,
        metrics: ModuleMetricsDetail,
        description: str,
        *,
        metric_name: str,
        observed_value: float,
        threshold_value: float,
        confidence: FindingConfidence = FindingConfidence.MEDIUM,
    ) -> ArchitectureFinding:

        return ArchitectureFinding(
            rule_id=definition.rule_id,
            rule_version="1.0.0",
            title=definition.title,
            category=FindingCategory.ARCHITECTURE,
            finding_type=definition.finding_type,
            severity=definition.severity,
            confidence=confidence,
            description=description,
            location=FindingLocation(
                file_path=metrics.file_path,
                start_line=1,
            ),
            evidence=[
                FindingEvidence(
                    description=description,
                    metric_name=metric_name,
                    observed_value=observed_value,
                    threshold_value=threshold_value,
                )
            ],
            recommendation=definition.recommendation,
            architecture=ArchitectureMetadata(),
        )

    def evaluate(
        self,
        metrics: ModuleMetricsDetail,
    ) -> list[ArchitectureFinding]:

        findings = []

        outgoing = metrics.coupling.efferent_coupling
        incoming = metrics.coupling.afferent_coupling

        if outgoing >= HIGH_EFFERENT_COUPLING_THRESHOLD:

            definition = ModuleRuleDefinition(
                rule_id="ARCH-002",
                title="High outgoing module coupling",
                finding_type=FindingType.HIGH_COUPLING,
                severity=FindingSeverity.MEDIUM,
                recommendation=(
                    "Review the module responsibilities and "
                    "consider separating unrelated dependencies "
                    "or introducing suitable abstractions."
                ),
            )

            findings.append(
                self.create_finding(
                    definition,
                    metrics,
                    f"Module depends on {outgoing} internal modules.",
                    metric_name="efferent_coupling",
                    observed_value=outgoing,
                    threshold_value=HIGH_EFFERENT_COUPLING_THRESHOLD,
                )
            )

        if incoming >= HIGH_AFFERENT_COUPLING_THRESHOLD:

            definition = ModuleRuleDefinition(
                rule_id="ARCH-003",
                title="High incoming module coupling",
                finding_type=FindingType.HIGH_COUPLING,
                severity=FindingSeverity.LOW,
                recommendation=(
                    "Review the stability of the module's public "
                    "interfaces. Protect dependent modules through "
                    "compatibility tests and controlled changes."
                ),
            )

            findings.append(
                self.create_finding(
                    definition,
                    metrics,
                    (
                        f"{incoming} internal modules depend on "
                        "this module, increasing its change impact."
                    ),
                    metric_name="afferent_coupling",
                    observed_value=incoming,
                    threshold_value=HIGH_AFFERENT_COUPLING_THRESHOLD,
                )
            )

        if self.has_low_cohesion(metrics):

            definition = ModuleRuleDefinition(
                rule_id="ARCH-004",
                title="Low estimated module cohesion",
                finding_type=FindingType.LOW_COHESION,
                severity=FindingSeverity.MEDIUM,
                recommendation=(
                    "Review whether unrelated functions can be "
                    "organized into focused modules. Confirm "
                    "responsibilities before restructuring."
                ),
            )

            findings.append(
                self.create_finding(
                    definition,
                    metrics,
                    (
                        "The module has limited detected relationships "
                        "between its top-level functions."
                    ),
                    metric_name="module_cohesion",
                    observed_value=metrics.cohesion.cohesion,
                    threshold_value=LOW_MODULE_COHESION_THRESHOLD,
                    confidence=FindingConfidence.LOW,
                )
            )

        signals = self.get_god_module_signals(metrics)

        if len(signals) >= GOD_MODULE_MIN_SIGNALS:

            definition = ModuleRuleDefinition(
                rule_id="ARCH-005",
                title="Potential god module",
                finding_type=FindingType.GOD_MODULE,
                severity=FindingSeverity.HIGH,
                recommendation=(
                    "Review module responsibilities and identify "
                    "independent components that can be extracted "
                    "without breaking existing behavior."
                ),
            )

            findings.append(
                self.create_finding(
                    definition,
                    metrics,
                    (
                        "Module exhibits multiple complexity signals: "
                        + ", ".join(signals)
                    ),
                    metric_name="god_module_signals",
                    observed_value=len(signals),
                    threshold_value=GOD_MODULE_MIN_SIGNALS,
                )
            )

        return findings
