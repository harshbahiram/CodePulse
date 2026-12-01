from app.rules.registry import RuleRegistry

from app.rules.quality.complexity_rules import (
    CyclomaticComplexityRule,
    CognitiveComplexityRule
)

from app.rules.quality.size_rules import (
    FunctionLengthRule,
    FunctionParameterRule,
    ClassLengthRule,
    ClassMethodCountRule
)


def create_default_quality_registry() -> RuleRegistry:

    registry = RuleRegistry()

    registry.register(
        CyclomaticComplexityRule()
    )

    registry.register(
        CognitiveComplexityRule()
    )

    registry.register(
        FunctionLengthRule()
    )

    registry.register(
        FunctionParameterRule()
    )

    registry.register(
        ClassLengthRule()
    )

    registry.register(
        ClassMethodCountRule()
    )

    return registry