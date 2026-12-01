from pydantic import BaseModel, Field, model_validator


class RuleConfiguration(BaseModel):

    enabled_rules: set[str] | None = None

    disabled_rules: set[str] = Field(
        default_factory=set
    )

    @model_validator(mode="after")
    def validate_configuration(self):

        if self.enabled_rules is not None:

            overlapping = (
                self.enabled_rules
                & self.disabled_rules
            )

            if overlapping:

                raise ValueError(
                    "A rule cannot be both enabled and disabled"
                )

        return self

    def is_enabled(
        self,
        rule_id: str,
        default_enabled: bool = True
    ) -> bool:

        if rule_id in self.disabled_rules:

            return False

        if self.enabled_rules is not None:

            return rule_id in self.enabled_rules

        return default_enabled