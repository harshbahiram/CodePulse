from time import perf_counter
import tracemalloc

from app.analyzers.quality.code_quality_analyzer import (
    CodeQualityAnalyzer
)

from test_code_quality_analyzer import make_context


def generate_repository(
    file_count=10,
    functions_per_file=10
):

    files = {}

    for file_index in range(file_count):

        functions = []

        for function_index in range(
            functions_per_file
        ):

            functions.append(
                f"def process_{file_index}_{function_index}(value):\n"
                f"    result = value + {function_index}\n"
                "    if result > 10:\n"
                "        return result\n"
                "    return 0\n"
            )

        files[f"module_{file_index}.py"] = (
            "\n".join(functions)
        )

    return files


def benchmark(
    file_count,
    functions_per_file
):

    files = generate_repository(
        file_count,
        functions_per_file
    )

    context = make_context(files)

    analyzer = CodeQualityAnalyzer()

    tracemalloc.start()

    try:

        started = perf_counter()

        result = analyzer.analyze(context)

        duration = perf_counter() - started

        _, peak_memory = (
            tracemalloc.get_traced_memory()
        )

    finally:

        tracemalloc.stop()

    print(
        f"\nFiles: {file_count}"
        f"\nFunctions: {result.metrics.total_functions}"
        f"\nLines: {result.metrics.total_lines}"
        f"\nDuration: {duration:.3f} seconds"
        f"\nPeak traced memory: "
        f"{peak_memory / (1024 * 1024):.2f} MiB"
        f"\nFindings: {len(result.findings)}"
        f"\nFailed rules: {result.statistics.failed_rules}"
    )

    return result


def test_small_repository_performance():

    result = benchmark(
        file_count=5,
        functions_per_file=10
    )

    assert result.metrics.total_functions == 50

    assert result.statistics.failed_rules == 0


def test_medium_repository_performance():

    result = benchmark(
        file_count=20,
        functions_per_file=20
    )

    assert result.metrics.total_functions == 400

    assert result.statistics.failed_rules == 0


def test_large_repository_performance():

    result = benchmark(
        file_count=50,
        functions_per_file=20
    )

    assert result.metrics.total_functions == 1000

    assert result.statistics.failed_rules == 0