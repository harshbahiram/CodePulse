from app.rules.registry import RuleRegistry


def create_default_security_registry() -> RuleRegistry:

    registry = RuleRegistry()

    return registry