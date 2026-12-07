from app.rules.registry import RuleRegistry


def create_default_architecture_registry() -> RuleRegistry:
    registry = RuleRegistry()

    return registry