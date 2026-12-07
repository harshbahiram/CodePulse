"""Run from backend with python -m benchmarks.token_windows."""
from statistics import median
from timeit import repeat

from app.services.recommendation_context import snippet, snippets


def main():
    source = "value = compute(item, 42)\n" * 1500
    lines = list(range(100, 1350, 50))
    def independent():
        return {line: snippet(source, line) for line in lines}
    def batched():
        return snippets(source, lines)
    assert independent() == batched()
    for name, operation in (("independent", independent), ("batched", batched)):
        elapsed = median(repeat(operation, number=1, repeat=7))
        print(f"{name}: {elapsed * 1000:.2f} ms median (7 runs, 25 windows, 1500 lines)")


if __name__ == "__main__":
    main()
