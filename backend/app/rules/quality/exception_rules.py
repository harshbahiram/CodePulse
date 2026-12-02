from abc import abstractmethod

from app.rules.base import (
    BaseRule,
    RuleContext,
    RuleMetadata
)

from app.metrics.exception_handling import (
    ExceptionHandlingAnalyzer,
    ExceptionHandlerInfo
)

from app.schemas.finding import (
    Finding,
    FindingCategory,
    FindingType,
    FindingSeverity,
    FindingConfidence,
    FindingLocation,
    FindingEvidence
)

class BaseExceptionRule(BaseRule):

    @abstractmethod
    def matches(
        self,
        handler: ExceptionHandlerInfo
    ) -> bool:

        raise NotImplementedError

    @abstractmethod
    def build_finding(
        self,
        path: str,
        handler: ExceptionHandlerInfo
    ) -> Finding:

        raise NotImplementedError

    @staticmethod
    def build_location(
        path: str,
        handler: ExceptionHandlerInfo
    ) -> FindingLocation:

        return FindingLocation(
            file_path=path,

            start_line=handler.start_line,

            end_line=handler.end_line,

            start_column=handler.start_column,

            end_column=handler.end_column
        )

    def analyze(
        self,
        context: RuleContext
    ) -> list[Finding]:

        result = ExceptionHandlingAnalyzer().analyze(
            context.parsed_file.tree
        )

        return [
            self.build_finding(
                context.parsed_file.path,
                handler
            )

            for handler in result.handlers

            if self.matches(handler)
        ]

class BareExceptRule(BaseExceptionRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="CQ-013",

            name="Bare except clause",

            description=(
                "Detects exception handlers without "
                "an explicit exception type"
            ),

            category=FindingCategory.CODE_QUALITY,

            finding_type=FindingType.ERROR_HANDLING,

            default_severity=FindingSeverity.MEDIUM
        )

    def matches(self, handler):

        return (
            handler.is_bare

            and not handler.directly_reraises
        )

    def build_finding(self, path, handler):

        return self.create_finding(
            location=self.build_location(
                path,
                handler
            ),

            description=(
                "A bare except clause catches all "
                "exceptions, including system-exiting "
                "exceptions such as KeyboardInterrupt "
                "and SystemExit."
            ),

            evidence=[
                FindingEvidence(
                    description=(
                        "Exception type is not specified"
                    ),

                    metric_name="bare_except",

                    observed_value=1,

                    threshold_value=0
                )
            ],

            recommendation=(
                "Catch specific expected exception "
                "types. Use a broader handler only "
                "when required by the application's "
                "error-handling strategy."
            ),

            confidence=FindingConfidence.HIGH
        )

class BroadExceptionRule(BaseExceptionRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="CQ-014",

            name="Broad exception handling",

            description=(
                "Detects handlers catching broad "
                "exception types"
            ),

            category=FindingCategory.CODE_QUALITY,

            finding_type=FindingType.ERROR_HANDLING,

            default_severity=FindingSeverity.LOW
        )

    def matches(self, handler):

        return (
            bool(handler.broad_exception_types)

            and not handler.directly_reraises
        )

    def build_finding(self, path, handler):

        exception_types = ", ".join(
            handler.broad_exception_types
        )

        severity = (
            FindingSeverity.MEDIUM

            if any(
                name in {
                    "BaseException",
                    "BaseExceptionGroup"
                }

                for name in
                handler.broad_exception_types
            )

            else FindingSeverity.LOW
        )

        return self.create_finding(
            location=self.build_location(
                path,
                handler
            ),

            description=(
                f"The handler catches broad exception "
                f"type(s): {exception_types}. This may "
                f"hide unexpected failures."
            ),

            evidence=[
                FindingEvidence(
                    description=(
                        "Broad exception type detected"
                    ),

                    metric_name="broad_exception_types",

                    observed_value=len(
                        handler.broad_exception_types
                    )
                )
            ],

            recommendation=(
                "Review whether specific exception "
                "types can be handled separately. "
                "Retain broad handling where required "
                "at application boundaries."
            ),

            severity=severity,

            confidence=FindingConfidence.MEDIUM
        )

class SilentExceptionRule(BaseExceptionRule):

    @property
    def metadata(self):

        return RuleMetadata(
            rule_id="CQ-015",

            name="Silently ignored exception",

            description=(
                "Detects exception handlers without "
                "meaningful handling statements"
            ),

            category=FindingCategory.CODE_QUALITY,

            finding_type=FindingType.ERROR_HANDLING,

            default_severity=FindingSeverity.MEDIUM
        )

    def matches(self, handler):

        return handler.is_silent

    def build_finding(self, path, handler):

        return self.create_finding(
            location=self.build_location(
                path,
                handler
            ),

            description=(
                "The exception handler contains only "
                "pass statements or constant expressions. "
                "The caught failure is silently suppressed."
            ),

            evidence=[
                FindingEvidence(
                    description=(
                        "No meaningful exception handling "
                        "statement was identified"
                    ),

                    metric_name="silent_exception_handler",

                    observed_value=1,

                    threshold_value=0
                )
            ],

            recommendation=(
                "Verify whether suppressing this "
                "exception is intentional. Consider "
                "appropriate logging, recovery or "
                "exception propagation. Document "
                "intentional suppression."
            ),

            confidence=FindingConfidence.HIGH
        )

