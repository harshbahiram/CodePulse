from app.rules.registry import RuleRegistry

from app.rules.quality.complexity_rules import (
    CyclomaticComplexityRule,
    CognitiveComplexityRule
)


def create_default_quality_registry() -> RuleRegistry:

    registry = RuleRegistry()

    registry.register(
        CyclomaticComplexityRule()
    )

    registry.register(
        CognitiveComplexityRule()
    )

    return registry

