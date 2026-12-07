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

from app.rules.performance.blocking_rules import BLOCKING_RULES, BlockingOperationRule

from app.rules.performance.resource_rules import (
    UnclosedFileRule,
    UnclosedConnectionRule,
    UnmanagedHTTPClientRule,
    ExcessiveAllocationRule,
    RedundantCollectionCopyRule,
    FullFileReadRule,
)


def create_default_performance_registry() -> RuleRegistry:
    registry = RuleRegistry()

    registry.register(NestedLoopRule())
    registry.register(ExcessiveLoopNestingRule())
    registry.register(LinearMembershipRule())
    registry.register(RepeatedSortingRule())
    registry.register(RepeatedCollectionOperationRule())
    registry.register(StringConcatenationRule())
    registry.register(NPlusOneQueryRule())
    registry.register(DatabaseWriteLoopRule())
    registry.register(RepeatedCommitRule())
    registry.register(UnboundedRetrievalRule())
    registry.register(IndividualInsertRule())
    registry.register(UnclosedFileRule())
    registry.register(UnclosedConnectionRule())
    registry.register(UnmanagedHTTPClientRule())
    registry.register(ExcessiveAllocationRule())
    registry.register(RedundantCollectionCopyRule())
    registry.register(FullFileReadRule())

    for rule in BLOCKING_RULES:
        registry.register(BlockingOperationRule(*rule))

    return registry