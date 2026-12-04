from app.metrics.blocking_analysis import BlockingCallVisitor, CALLS_BY_RULE
from app.rules.base import RuleMetadata
from app.rules.performance.base import BasePerformanceRule
from app.schemas.finding import (
    FindingCategory, FindingConfidence, FindingEvidence, FindingLocation,
    FindingSeverity, FindingType,
)
from app.schemas.performance import PerformanceDimension, PerformanceImpact


class BlockingOperationRule(BasePerformanceRule):
    dimension = PerformanceDimension.ASYNCHRONOUS

    def __init__(self, rule_id, name, recommendation):
        self._metadata = RuleMetadata(
            rule_id=rule_id,
            name=name,
            description="A synchronous operation in a coroutine may stall its event loop.",
            category=FindingCategory.PERFORMANCE,
            finding_type=FindingType.BLOCKING_ASYNC_OPERATION,
            default_severity=FindingSeverity.MEDIUM,
        )
        self.recommendation = recommendation

    @property
    def metadata(self):
        return self._metadata

    def analyze(self, context):
        visitor = BlockingCallVisitor(CALLS_BY_RULE[self.metadata.rule_id])
        visitor.visit(context.parsed_file.tree)
        return [
            self.create_performance_finding(
                location=FindingLocation(
                    file_path=context.parsed_file.path, start_line=node.lineno,
                    end_line=node.end_lineno, start_column=node.col_offset,
                ),
                description=self.metadata.description,
                recommendation=self.recommendation,
                confidence=FindingConfidence.MEDIUM,
                evidence=[FindingEvidence(description=f"Synchronous call to {operation}")],
                impacts=[PerformanceImpact.LATENCY],
            )
            for node, operation in visitor.calls
        ]


BLOCKING_RULES = (
    ("PERF-018", "Blocking sleep in coroutine", "Use an awaited asynchronous sleep."),
    ("PERF-019", "Synchronous HTTP in coroutine", "Use an asynchronous HTTP client or offload the request."),
    ("PERF-020", "Blocking subprocess in coroutine", "Use asyncio subprocess APIs and await completion."),
    ("PERF-021", "Synchronous file I/O in coroutine", "Offload the file operation with asyncio.to_thread."),
    ("PERF-022", "Synchronous database I/O in coroutine", "Use an asynchronous driver or an appropriate worker."),
    ("PERF-023", "Blocking wait or network call in coroutine", "Use asynchronous synchronization or offload blocking work."),
)
