from collections.abc import Mapping
from statistics import mean

from app.parsers.python_parser import (
    ParsedPythonFile
)

from app.metrics.function_discovery import (
    FunctionDiscovery
)

from app.metrics.class_discovery import (
    ClassDiscovery
)

from app.metrics.complexity import (
    ComplexityCalculator
)

from app.metrics.size_metrics import (
    FunctionSizeCalculator,
    discover_method_nodes
)

from app.metrics.control_flow import (
    ControlFlowCalculator
)

from app.metrics.duplication import (
    DuplicationDetector
)

from app.schemas.quality_metrics import (
    RepositoryQualityMetrics
)

class RepositoryMetricsCalculator:

    @staticmethod
    def _average(values):

        return (
            round(mean(values), 2)
            if values
            else 0.0
        )

    @staticmethod
    def _maximum(values):

        return max(values, default=0)

    def calculate(
        self,
        parsed_files: Mapping[str, ParsedPythonFile]
    ) -> RepositoryQualityMetrics:

        total_lines = 0

        non_empty_lines = 0

        blank_lines = 0

        total_functions = 0

        total_classes = 0

        async_functions = 0

        total_returns = 0

        cyclomatic_values = []

        cognitive_values = []

        function_lines = []

        parameter_counts = []

        nesting_values = []

        complexity_calculator = ComplexityCalculator()

        size_calculator = FunctionSizeCalculator()

        flow_calculator = ControlFlowCalculator()

        for path in sorted(parsed_files):

            parsed = parsed_files[path]

            if parsed.path != path:

                raise ValueError(
                    "Parsed file path mismatch"
                )

            total_lines += parsed.metrics.total_lines

            non_empty_lines += (
                parsed.metrics.non_empty_lines
            )

            blank_lines += parsed.metrics.blank_lines

            functions = FunctionDiscovery().discover(
                parsed.tree
            )

            classes = ClassDiscovery().discover(
                parsed.tree
            )

            method_nodes = discover_method_nodes(
                parsed.tree
            )

            total_functions += len(functions)

            total_classes += len(classes)

            for target in functions:

                if target.is_async:

                    async_functions += 1

                complexity = (
                    complexity_calculator.calculate(
                        target.node
                    )
                )

                size = size_calculator.calculate(
                    target.node,

                    is_method=(
                        target.node in method_nodes
                    )
                )

                flow = flow_calculator.calculate(
                    target.node
                )

                cyclomatic_values.append(
                    complexity.cyclomatic_complexity
                )

                cognitive_values.append(
                    complexity.cognitive_complexity
                )

                function_lines.append(
                    size.total_lines
                )

                parameter_counts.append(
                    size.total_parameters
                )

                nesting_values.append(
                    flow.max_nesting_depth
                )

                total_returns += (
                    flow.total_return_statements
                )

        duplication = DuplicationDetector().detect(
            dict(parsed_files)
        ).metrics

        return RepositoryQualityMetrics(
            total_files=len(parsed_files),

            total_lines=total_lines,

            non_empty_lines=non_empty_lines,

            blank_lines=blank_lines,

            total_functions=total_functions,

            total_classes=total_classes,

            async_functions=async_functions,

            average_cyclomatic_complexity=(
                self._average(cyclomatic_values)
            ),

            max_cyclomatic_complexity=(
                self._maximum(cyclomatic_values)
            ),

            average_cognitive_complexity=(
                self._average(cognitive_values)
            ),

            max_cognitive_complexity=(
                self._maximum(cognitive_values)
            ),

            average_function_lines=(
                self._average(function_lines)
            ),

            max_function_lines=(
                self._maximum(function_lines)
            ),

            average_function_parameters=(
                self._average(parameter_counts)
            ),

            max_function_parameters=(
                self._maximum(parameter_counts)
            ),

            average_nesting_depth=(
                self._average(nesting_values)
            ),

            max_nesting_depth=(
                self._maximum(nesting_values)
            ),

            total_return_statements=total_returns,

            duplicate_groups=duplication.total_groups,

            duplicated_lines=duplication.duplicated_lines,

            duplication_percentage=(
                duplication.duplication_percentage
            ),

            duplication_truncated=duplication.truncated
        )

