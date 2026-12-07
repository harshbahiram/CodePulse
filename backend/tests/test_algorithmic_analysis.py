import ast

import pytest

from app.metrics.algorithmic_analysis import (
    AlgorithmicAnalyzer,
    AlgorithmicPatternType,
)


def analyze(source):
    return AlgorithmicAnalyzer().analyze(
        ast.parse(source)
    )


def pattern_types(source):
    return {
        pattern.pattern_type
        for pattern in analyze(source)
    }


def test_empty_source():
    assert analyze("") == []


def test_single_loop():
    assert analyze("""
for item in items:
    process(item)
""") == []


def test_nested_loops():
    assert AlgorithmicPatternType.NESTED_LOOP in (
        pattern_types("""
for first in items:
    for second in items:
        process(first, second)
""")
    )


def test_triple_nested_loops():
    result = pattern_types("""
for a in items:
    for b in items:
        for c in items:
            process(a, b, c)
""")

    assert AlgorithmicPatternType.NESTED_LOOP in result

    assert (
        AlgorithmicPatternType.EXCESSIVE_LOOP_NESTING
        in result
    )


def test_constant_inner_loop():
    assert analyze("""
for item in items:
    for attempt in range(3):
        process(item)
""") == []


def test_constant_outer_loop():
    assert analyze("""
for attempt in range(3):
    for item in items:
        process(item)
""") == []


def test_large_constant_loop():
    assert AlgorithmicPatternType.NESTED_LOOP in (
        pattern_types("""
for item in items:
    for i in range(100):
        process(item)
""")
    )


def test_nested_while_loops():
    assert AlgorithmicPatternType.NESTED_LOOP in (
        pattern_types("""
while condition:
    while other_condition:
        process()
""")
    )


def test_sequential_loops():
    assert analyze("""
for item in items:
    process(item)

for item in items:
    process(item)
""") == []


def test_list_membership():
    assert AlgorithmicPatternType.LINEAR_MEMBERSHIP in (
        pattern_types("""
allowed = [1, 2, 3]

for item in items:
    if item in allowed:
        process(item)
""")
    )


def test_tuple_membership():
    assert AlgorithmicPatternType.LINEAR_MEMBERSHIP in (
        pattern_types("""
allowed = (1, 2, 3)

for item in items:
    if item not in allowed:
        process(item)
""")
    )


def test_set_membership():
    assert analyze("""
allowed = {1, 2, 3}

for item in items:
    if item in allowed:
        process(item)
""") == []


def test_dictionary_membership():
    assert analyze("""
allowed = {1: True, 2: True}

for item in items:
    if item in allowed:
        process(item)
""") == []


def test_unknown_collection():
    assert analyze("""
for item in items:
    if item in allowed:
        process(item)
""") == []


def test_collection_reassignment():
    assert analyze("""
allowed = [1, 2, 3]
allowed = {1, 2, 3}

for item in items:
    if item in allowed:
        process(item)
""") == []


def test_sorting_inside_loop():
    assert AlgorithmicPatternType.REPEATED_SORTING in (
        pattern_types("""
for item in items:
    result = sorted(values)
""")
    )


def test_sorting_outside_loop():
    assert analyze("""
result = sorted(values)

for item in items:
    process(result)
""") == []


@pytest.mark.parametrize(
    "operation",
    ["sum", "min", "max", "list", "tuple", "set"],
)
def test_collection_operations(operation):
    source = f"""
for item in items:
    result = {operation}(values)
"""

    assert (
        AlgorithmicPatternType.REPEATED_COLLECTION_OPERATION
        in pattern_types(source)
    )


def test_scalar_max_not_reported():
    assert analyze("""
for item in items:
    result = max(item, 10)
""") == []


def test_string_concatenation():
    assert (
        AlgorithmicPatternType.STRING_CONCATENATION
        in pattern_types("""
result = ""

for item in items:
    result += str(item)
""")
    )


def test_numeric_accumulation():
    assert analyze("""
total = 0

for item in items:
    total += item
""") == []


def test_shadowed_sorted():
    assert analyze("""
def sorted(value):
    return value

for item in items:
    result = sorted(item)
""") == []


def test_function_scope_isolation():
    assert analyze("""
for item in items:
    def process():
        for value in values:
            print(value)
""") == []


def test_nested_comprehension():
    assert AlgorithmicPatternType.NESTED_LOOP in (
        pattern_types("""
result = [
    (a, b)
    for a in first
    for b in second
]
""")
    )


def test_constant_comprehension():
    assert analyze("""
result = [
    (a, b)
    for a in first
    for b in range(3)
]
""") == []


def test_async_nested_loops():
    assert AlgorithmicPatternType.NESTED_LOOP in (
        pattern_types("""
async def process():
    async for a in first:
        async for b in second:
            consume(a, b)
""")
    )


def test_conditional_collection_types():
    assert analyze("""
if condition:
    allowed = [1, 2]
else:
    allowed = {1, 2}

for item in items:
    if item in allowed:
        process(item)
""") == []


def test_deterministic_results():
    source = """
for item in items:
    result = sorted(values)
    total = sum(values)
"""

    assert analyze(source) == analyze(source)


def test_pattern_location():
    result = analyze(
        "for item in items:\n"
        "    result = sorted(values)\n"
    )

    assert result[0].line_number == 2
    assert result[0].column == 13


def test_pattern_limit(monkeypatch):
    monkeypatch.setattr(
        "app.metrics.algorithmic_analysis."
        "MAX_ALGORITHMIC_PATTERNS_PER_FILE",
        1,
    )

    with pytest.raises(
        RuntimeError,
        match="Algorithmic pattern limit",
    ):
        analyze("""
for item in items:
    a = sorted(values)
    b = sum(values)
""")