from app.rules.registry import RuleRegistry

from app.rules.security.dangerous_function_rules import (
    UnsafeEvalRule,
    UnsafeExecRule,
    DynamicCompileRule,
    UnsafeDynamicImportRule
)

from app.rules.security.sql_injection_rules import (
    SQLFStringRule,
    SQLConcatenationRule,
    SQLFormattingRule,
    DynamicSQLExecutionRule
)

from app.rules.security.command_injection_rules import (
    UnsafeOSSystemRule,
    SubprocessShellRule,
    DynamicShellCommandRule,
    UnsafeOSPopenRule
)


def create_default_security_registry() -> RuleRegistry:

    registry = RuleRegistry()

    registry.register(UnsafeEvalRule())

    registry.register(UnsafeExecRule())

    registry.register(DynamicCompileRule())

    registry.register(UnsafeDynamicImportRule())

    registry.register(SQLFStringRule())

    registry.register(SQLConcatenationRule())

    registry.register(SQLFormattingRule())

    registry.register(DynamicSQLExecutionRule())

    registry.register(UnsafeOSSystemRule())

    registry.register(SubprocessShellRule())

    registry.register(DynamicShellCommandRule())

    registry.register(UnsafeOSPopenRule())
    
    return registry