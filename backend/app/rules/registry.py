from app.rules.base import BaseRule

from app.schemas.rule_config import (
    RuleConfiguration
)


class RuleRegistry:

    def __init__(self):

        self._rules: dict[str, BaseRule] = {}

    def register(
        self,
        rule: BaseRule
    ) -> None:

        if not isinstance(rule, BaseRule):

            raise TypeError(
                "Rule must inherit from BaseRule"
            )

        rule_id = rule.metadata.rule_id

        if rule_id in self._rules:

            raise ValueError(
                f"Rule already registered: {rule_id}"
            )

        self._rules[rule_id] = rule

    def unregister(
        self,
        rule_id: str
    ) -> None:

        if rule_id not in self._rules:

            raise KeyError(rule_id)

        del self._rules[rule_id]

    def get_rule(
        self,
        rule_id: str
    ) -> BaseRule:

        return self._rules[rule_id]

    def get_all_rules(
        self
    ) -> list[BaseRule]:

        return [
            self._rules[rule_id]
            for rule_id in sorted(self._rules)
        ]

    def get_enabled_rules(
        self,
        configuration: RuleConfiguration | None = None
    ) -> list[BaseRule]:

        configuration = (
            configuration
            or RuleConfiguration()
        )

        configured_ids = (
            (configuration.enabled_rules or set())
            | configuration.disabled_rules
        )

        unknown_ids = (
            configured_ids - self._rules.keys()
        )

        if unknown_ids:

            raise ValueError(
                "Configuration contains unknown rule IDs"
            )

        return [
            rule
            for rule in self.get_all_rules()
            if configuration.is_enabled(
                rule.metadata.rule_id,
                rule.metadata.enabled
            )
        ]

    @property
    def total_rules(self) -> int:

        return len(self._rules)