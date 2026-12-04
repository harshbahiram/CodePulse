import pytest

from pydantic import ValidationError

from app.schemas.architecture import (
    ApplicationLayer,
    ArchitectureMetadata,
    ArchitectureFinding,
    ArchitectureAnalysisResult,
    ArchitectureAnalysisStatistics,
    ModuleArchitectureMetrics,
    ModuleLayerClassification,
)

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence,
    FindingLocation,
)

from app.schemas.intelligence import AnalysisStatus

from app.rules.base import RuleMetadata

from app.rules.architecture.base import BaseArchitectureRule

from app.rules.architecture.default_registry import (
    create_default_architecture_registry,
)

from app.rules.security.default_registry import (
    create_default_security_registry,
)

from app.core.architecture_policy import (
    MAX_ARCHITECTURE_ANALYZED_FILES,
    MAX_ARCHITECTURE_GRAPH_NODES,
    MAX_ARCHITECTURE_GRAPH_EDGES,
    LAYER_DIRECTORY_HINTS,
    RESTRICTED_LAYER_DEPENDENCIES,
)


class SampleArchitectureRule(BaseArchitectureRule):

    @property
    def metadata(self):
        return RuleMetadata(
            rule_id="ARCH-999",
            name="Synthetic architecture rule",
            description="Synthetic architecture finding",
            category=FindingCategory.ARCHITECTURE,
            finding_type=FindingType.HIGH_COUPLING,
            default_severity=FindingSeverity.MEDIUM,
        )

    def analyze(self, context):
        return [
            self.create_architecture_finding(
                location=FindingLocation(
                    file_path="main.py",
                    start_line=1,
                ),
                description="Synthetic coupling issue",
                recommendation="Review module dependencies",
                architecture=ArchitectureMetadata(
                    metric_name="efferent_coupling",
                    observed_value=15,
                    threshold_value=10,
                ),
            )
        ]


def test_architecture_category():
    assert FindingCategory.ARCHITECTURE.value == "architecture"


def test_application_layers():
    assert ApplicationLayer.DOMAIN.value == "domain"
    assert ApplicationLayer.UNKNOWN.value == "unknown"


def test_layer_classification_defaults():
    result = ModuleLayerClassification(
        module_name="example",
        file_path="example.py",
    )

    assert result.layer == ApplicationLayer.UNKNOWN
    assert result.confidence == FindingConfidence.LOW


@pytest.mark.parametrize(
    "ca, ce, expected",
    [
        (3, 2, 0.4),
        (10, 0, 0.0),
        (0, 10, 1.0),
        (5, 5, 0.5),
        (0, 0, None),
    ],
)
def test_instability_calculation(ca, ce, expected):
    metrics = ModuleArchitectureMetrics(
        module_name="example",
        file_path="example.py",
        afferent_coupling=ca,
        efferent_coupling=ce,
    )

    assert metrics.instability == expected


def test_invalid_instability_rejected():
    with pytest.raises(ValidationError):
        ModuleArchitectureMetrics(
            module_name="example",
            file_path="example.py",
            afferent_coupling=5,
            efferent_coupling=5,
            instability=0.9,
        )


def test_invalid_coupling_rejected():
    with pytest.raises(ValidationError):
        ModuleArchitectureMetrics(
            module_name="example",
            file_path="example.py",
            efferent_coupling=-1,
        )


def test_invalid_cohesion_rejected():
    with pytest.raises(ValidationError):
        ModuleArchitectureMetrics(
            module_name="example",
            file_path="example.py",
            cohesion=1.5,
        )


def test_unmeasured_cohesion():
    metrics = ModuleArchitectureMetrics(
        module_name="example",
        file_path="example.py",
    )

    assert metrics.cohesion is None


def test_architecture_finding_creation():
    finding = SampleArchitectureRule().analyze(None)[0]

    assert isinstance(finding, ArchitectureFinding)
    assert finding.rule_id == "ARCH-999"
    assert finding.category == FindingCategory.ARCHITECTURE
    assert finding.architecture.observed_value == 15


def test_architecture_finding_serialization():
    finding = SampleArchitectureRule().analyze(None)[0]

    data = finding.model_dump(mode="json")

    assert data["architecture"]["metric_name"] == (
        "efferent_coupling"
    )


def test_architecture_fingerprint_deterministic():
    first = SampleArchitectureRule().analyze(None)[0]
    second = SampleArchitectureRule().analyze(None)[0]

    assert first.fingerprint == second.fingerprint


def test_invalid_file_statistics():
    with pytest.raises(ValidationError):
        ArchitectureAnalysisStatistics(
            total_candidate_files=5,
            analyzed_files=2,
        )


def test_invalid_module_statistics():
    with pytest.raises(ValidationError):
        ArchitectureAnalysisStatistics(
            total_modules=2,
            classified_modules=3,
        )


def test_invalid_severity_statistics():
    with pytest.raises(ValidationError):
        ArchitectureAnalysisStatistics(
            total_findings=1,
        )


def test_empty_architecture_result():
    result = ArchitectureAnalysisResult(
        analyzer_name="architecture_analyzer",
        status=AnalysisStatus.SKIPPED,
    )

    assert result.findings == []
    assert result.statistics.total_findings == 0


def test_result_count_validation():
    finding = SampleArchitectureRule().analyze(None)[0]

    with pytest.raises(ValidationError):
        ArchitectureAnalysisResult(
            analyzer_name="architecture_analyzer",
            status=AnalysisStatus.SUCCESS,
            findings=[finding],
        )


def test_architecture_registry_empty():
    registry = create_default_architecture_registry()

    assert registry.total_rules == 0


def test_architecture_registry_independent():
    first = create_default_architecture_registry()
    second = create_default_architecture_registry()

    first.register(SampleArchitectureRule())

    assert first.total_rules == 1
    assert second.total_rules == 0


def test_security_registry_unaffected():
    registry = create_default_security_registry()

    assert registry.total_rules == 23


def test_architecture_resource_limits():
    assert MAX_ARCHITECTURE_ANALYZED_FILES > 0
    assert MAX_ARCHITECTURE_GRAPH_NODES > 0
    assert MAX_ARCHITECTURE_GRAPH_EDGES > 0


def test_layer_hints():
    assert "services" in LAYER_DIRECTORY_HINTS["application"]
    assert "routes" in LAYER_DIRECTORY_HINTS["presentation"]


def test_restricted_layer_dependencies():
    assert (
        "domain",
        "presentation",
    ) in RESTRICTED_LAYER_DEPENDENCIES