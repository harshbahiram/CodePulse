from app.rules.registry import RuleRegistry


def create_default_performance_registry() -> RuleRegistry:
    registry = RuleRegistry()

    return registry