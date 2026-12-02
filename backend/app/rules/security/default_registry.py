from app.rules.registry import RuleRegistry

from app.rules.security.dangerous_function_rules import (
    UnsafeEvalRule,
    UnsafeExecRule,
    DynamicCompileRule,
    UnsafeDynamicImportRule
)


def create_default_security_registry() -> RuleRegistry:

    registry = RuleRegistry()

    registry.register(
        UnsafeEvalRule()
    )

    registry.register(
        UnsafeExecRule()
    )

    registry.register(
        DynamicCompileRule()
    )

    registry.register(
        UnsafeDynamicImportRule()
    )

    return registry