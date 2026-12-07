from app.rules.registry import RuleRegistry

from app.rules.performance.algorithmic_rules import (
    NestedLoopRule,
    ExcessiveLoopNestingRule,
    LinearMembershipRule,
    RepeatedSortingRule,
    RepeatedCollectionOperationRule,
    StringConcatenationRule,
)

from app.rules.performance.database_rules import (
    NPlusOneQueryRule,
    DatabaseWriteLoopRule,
    RepeatedCommitRule,
    UnboundedRetrievalRule,
    IndividualInsertRule,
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

    # Database performance rules
    registry.register(NPlusOneQueryRule())

    registry.register(DatabaseWriteLoopRule())

    registry.register(RepeatedCommitRule())

    registry.register(UnboundedRetrievalRule())

    registry.register(IndividualInsertRule())

    return registry