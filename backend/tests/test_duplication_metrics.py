import pytest

from app.metrics.duplication import (
    DuplicationDetector
)

from app.parsers.python_parser import (
    PythonASTParser
)


BLOCK = """
data = read_data()
validate(data)
clean(data)
transform(data)
save(data)
log(data)
""".strip()


def make_files(sources):

    parser = PythonASTParser()

    return {
        path: parser.parse(path, source)
        for path, source in sources.items()
    }


def detect(sources):

    return DuplicationDetector().detect(
        make_files(sources)
    )

def test_cross_file_duplication():

    result = detect({
        "a.py": BLOCK,
        "b.py": BLOCK
    })

    assert result.metrics.total_groups == 1

    assert result.metrics.affected_files == 2

    assert result.metrics.total_occurrences == 2


def test_same_file_duplication():

    result = detect({
        "a.py": BLOCK + "\n\n" + BLOCK
    })

    assert result.metrics.total_groups >= 1

    assert result.metrics.affected_files == 1


def test_no_duplication():

    result = detect({
        "a.py": BLOCK
    })

    assert result.metrics.total_groups == 0


def test_short_block_ignored():

    result = detect({
        "a.py": "x = 1\ny = 2",
        "b.py": "x = 1\ny = 2"
    })

    assert result.metrics.total_groups == 0


def test_formatting_difference():

    result = detect({
        "a.py": BLOCK,
        "b.py": BLOCK.replace(" = ", "=")
    })

    assert result.metrics.total_groups == 1


def test_changed_statement():

    result = detect({
        "a.py": BLOCK,
        "b.py": BLOCK.replace(
            "save(data)",
            "delete(data)"
        )
    })

    assert result.metrics.total_groups == 0


def test_empty_input():

    result = detect({})

    assert result.metrics.total_groups == 0

    assert result.metrics.duplication_percentage == 0


def test_duplication_percentage():

    result = detect({
        "a.py": BLOCK,
        "b.py": BLOCK
    })

    assert result.metrics.duplicated_lines == 12

    assert result.metrics.total_analyzed_lines == 12

    assert result.metrics.duplication_percentage == 100


def test_occurrence_locations():

    result = detect({
        "a.py": BLOCK,
        "b.py": "\n\n" + BLOCK
    })

    first, second = result.groups[0].occurrences

    assert first.start_line == 1

    assert first.end_line == 6

    assert second.start_line == 3

    assert second.end_line == 8


def test_overlapping_lines_not_double_counted():

    source = BLOCK + "\nfinish(data)"

    result = detect({
        "a.py": source,
        "b.py": source
    })

    assert result.metrics.total_groups == 2

    assert result.metrics.duplicated_lines == 14

    assert result.metrics.duplication_percentage == 100


def test_overlapping_self_matches_excluded():

    result = detect({
        "a.py": "\n".join(
            ["x = 1"] * 7
        )
    })

    assert result.metrics.total_groups == 0


def test_duplicate_function_bodies():

    first = "def first():\n" + "\n".join(
        "    " + line
        for line in BLOCK.splitlines()
    )

    second = first.replace(
        "def first",
        "def second"
    )

    result = detect({
        "a.py": first,
        "b.py": second
    })

    assert result.metrics.total_groups == 1


def test_deterministic_results():

    first = detect({
        "a.py": BLOCK,
        "b.py": BLOCK
    })

    second = detect({
        "b.py": BLOCK,
        "a.py": BLOCK
    })

    assert first == second

def test_window_limit(monkeypatch):

    monkeypatch.setattr(
        "app.metrics.duplication."
        "MAX_DUPLICATION_WINDOWS",
        1
    )

    result = detect({
        "a.py": BLOCK,
        "b.py": BLOCK
    })

    assert result.metrics.truncated

    assert result.metrics.analyzed_windows == 1


def test_occurrence_limit(monkeypatch):

    monkeypatch.setattr(
        "app.metrics.duplication."
        "MAX_DUPLICATE_OCCURRENCES_PER_GROUP",
        2
    )

    result = detect({
        "a.py": BLOCK,
        "b.py": BLOCK,
        "c.py": BLOCK
    })

    assert result.metrics.truncated

    assert result.metrics.total_occurrences == 2


def test_group_limit(monkeypatch):

    monkeypatch.setattr(
        "app.metrics.duplication."
        "MAX_DUPLICATE_GROUPS",
        0
    )

    result = detect({
        "a.py": BLOCK,
        "b.py": BLOCK
    })

    assert result.metrics.truncated

    assert result.metrics.total_groups == 0


def test_invalid_statement_threshold():

    with pytest.raises(ValueError):

        DuplicationDetector(
            minimum_statements=1
        )


def test_invalid_line_threshold():

    with pytest.raises(ValueError):

        DuplicationDetector(
            minimum_lines=0
        )

