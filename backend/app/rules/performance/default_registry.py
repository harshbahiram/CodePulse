from app.rules.registry import RuleRegistry

from app.rules.performance.algorithmic_rules import (
    NestedLoopRule,
    ExcessiveLoopNestingRule,
    LinearMembershipRule,
    RepeatedSortingRule,
    RepeatedCollectionOperationRule,
    StringConcatenationRule,
)


def create_default_performance_registry() -> RuleRegistry:
    registry = RuleRegistry()

    # Algorithmic performance rules
    registry.register(NestedLoopRule())

    registry.register(ExcessiveLoopNestingRule())

    registry.register(LinearMembershipRule())

    registry.register(RepeatedSortingRule())

    registry.register(
        RepeatedCollectionOperationRule()
    )

    registry.register(StringConcatenationRule())

    return registry