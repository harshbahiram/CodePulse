import pytest

from app.rules.base import (
    BaseRule,
    RuleMetadata
)

from app.rules.registry import RuleRegistry

from app.schemas.rule_config import RuleConfiguration

from app.schemas.finding import (
    FindingCategory,
    FindingType,
    FindingSeverity
)


class SampleRule(BaseRule):

    def __init__(
        self,
        rule_id="CQ-999",
        enabled=True
    ):

        self._metadata = RuleMetadata(
            rule_id=rule_id,
            name="Sample rule",
            description="Rule engine test",
            category=FindingCategory.CODE_QUALITY,
            finding_type=FindingType.CODE_SMELL,
            default_severity=FindingSeverity.LOW,
            enabled=enabled
        )

    @property
    def metadata(self):

        return self._metadata

    def analyze(self, context):

        return []


def test_empty_registry():

    registry = RuleRegistry()

    assert registry.total_rules == 0


def test_register_rule():

    registry = RuleRegistry()

    registry.register(SampleRule())

    assert registry.total_rules == 1


def test_get_rule():

    registry = RuleRegistry()

    rule = SampleRule()

    registry.register(rule)

    assert registry.get_rule("CQ-999") is rule


def test_duplicate_registration():

    registry = RuleRegistry()

    registry.register(SampleRule())

    with pytest.raises(ValueError):

        registry.register(SampleRule())


def test_invalid_rule():

    registry = RuleRegistry()

    with pytest.raises(TypeError):

        registry.register(object())


def test_unregister_rule():

    registry = RuleRegistry()

    registry.register(SampleRule())

    registry.unregister("CQ-999")

    assert registry.total_rules == 0


def test_unknown_rule():

    registry = RuleRegistry()

    with pytest.raises(KeyError):

        registry.get_rule("CQ-999")


def test_deterministic_rule_order():

    registry = RuleRegistry()

    registry.register(SampleRule("CQ-003"))

    registry.register(SampleRule("CQ-001"))

    assert [
        rule.metadata.rule_id
        for rule in registry.get_all_rules()
    ] == ["CQ-001", "CQ-003"]


def test_disabled_by_default():

    registry = RuleRegistry()

    registry.register(
        SampleRule(enabled=False)
    )

    assert registry.get_enabled_rules() == []


def test_disable_rule():

    registry = RuleRegistry()

    registry.register(SampleRule())

    configuration = RuleConfiguration(
        disabled_rules={"CQ-999"}
    )

    assert registry.get_enabled_rules(
        configuration
    ) == []


def test_enable_specific_rule():

    registry = RuleRegistry()

    registry.register(SampleRule("CQ-001"))

    registry.register(SampleRule("CQ-002"))

    configuration = RuleConfiguration(
        enabled_rules={"CQ-002"}
    )

    enabled = registry.get_enabled_rules(
        configuration
    )

    assert len(enabled) == 1

    assert enabled[0].metadata.rule_id == "CQ-002"


def test_unknown_configuration_rule():

    registry = RuleRegistry()

    configuration = RuleConfiguration(
        enabled_rules={"CQ-999"}
    )

    with pytest.raises(ValueError):

        registry.get_enabled_rules(
            configuration
        )


def test_conflicting_configuration():

    with pytest.raises(ValueError):

        RuleConfiguration(
            enabled_rules={"CQ-001"},
            disabled_rules={"CQ-001"}
        )