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
from app.rules.quality.duplication_rule import CodeDuplicationRule

from app.rules.quality.unused_import_rule import (
    UnusedImportRule
)

from app.rules.quality.dead_code_rule import (
    DeadCodeRule
)

from app.rules.quality.code_smell_rules import (
    ExcessiveNestingRule,
    MutableDefaultArgumentRule,
    ExcessiveReturnRule
)

from app.rules.quality.exception_rules import (
    BareExceptRule,
    BroadExceptionRule,
    SilentExceptionRule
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

    registry.register(
        CodeDuplicationRule()
    )

    registry.register(
        UnusedImportRule()
    )

    registry.register(
        DeadCodeRule()
    )

    registry.register(
        ExcessiveNestingRule()
    )

    registry.register(
        MutableDefaultArgumentRule()
    )

    registry.register(
        ExcessiveReturnRule()
    )

    registry.register(
        BareExceptRule()
    )

    registry.register(
        BroadExceptionRule()
    )

    registry.register(
        SilentExceptionRule()
    )

    return registry