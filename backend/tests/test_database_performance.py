import ast

import pytest

from app.metrics.database_performance import (
    DatabasePerformanceAnalyzer,
    DatabasePatternType,
)


def analyze(source):
    return DatabasePerformanceAnalyzer().analyze(
        ast.parse(source)
    )


def pattern_types(source):
    return {
        pattern.pattern_type
        for pattern in analyze(source)
    }


def test_empty_source():
    assert analyze("") == []


def test_query_inside_loop():
    result = pattern_types("""
for user in users:
    order = session.query(Order).first()
""")

    assert DatabasePatternType.N_PLUS_ONE in result


def test_query_outside_loop():
    assert analyze("""
user = session.query(User).first()
""") == []


def test_django_query_inside_loop():
    result = pattern_types("""
for user in users:
    order = Order.objects.get(user_id=user.id)
""")

    assert DatabasePatternType.N_PLUS_ONE in result


def test_sql_select_inside_loop():
    result = pattern_types("""
for user in users:
    cursor.execute(
        "SELECT * FROM orders WHERE user_id = %s",
        (user.id,)
    )
""")

    assert DatabasePatternType.N_PLUS_ONE in result


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE users SET active = TRUE",
        "DELETE FROM users",
        "REPLACE INTO users VALUES (1)",
    ],
)
def test_sql_write_inside_loop(statement):
    source = f"""
for user in users:
    cursor.execute({statement!r})
"""

    assert DatabasePatternType.WRITE_IN_LOOP in (
        pattern_types(source)
    )


def test_sql_insert_inside_loop():
    result = pattern_types("""
for user in users:
    cursor.execute(
        "INSERT INTO users VALUES (%s)",
        (user.id,)
    )
""")

    assert (
        DatabasePatternType.INDIVIDUAL_INSERT
        in result
    )


def test_dynamic_sql_not_classified():
    assert analyze("""
for user in users:
    cursor.execute(query)
""") == []


def test_commit_inside_loop():
    result = pattern_types("""
for user in users:
    session.commit()
""")

    assert (
        DatabasePatternType.REPEATED_COMMIT
        in result
    )


def test_commit_outside_loop():
    assert analyze("""
session.commit()
""") == []


def test_unbounded_all():
    result = pattern_types("""
users = session.query(User).all()
""")

    assert (
        DatabasePatternType.UNBOUNDED_RETRIEVAL
        in result
    )


def test_bounded_all():
    assert analyze("""
users = session.query(User).limit(100).all()
""") == []


def test_fetchall():
    result = pattern_types("""
rows = cursor.fetchall()
""")

    assert (
        DatabasePatternType.UNBOUNDED_RETRIEVAL
        in result
    )


def test_fetchmany_outside_loop():
    assert analyze("""
rows = cursor.fetchmany(100)
""") == []


def test_individual_add():
    result = pattern_types("""
for user in users:
    session.add(user)
""")

    assert (
        DatabasePatternType.INDIVIDUAL_INSERT
        in result
    )


def test_django_individual_create():
    result = pattern_types("""
for user in users:
    User.objects.create(name=user.name)
""")

    assert (
        DatabasePatternType.INDIVIDUAL_INSERT
        in result
    )


@pytest.mark.parametrize(
    "source",
    [
        "session.add_all(users)",
        "User.objects.bulk_create(users)",
        "User.objects.bulk_update(users, ['name'])",
        "cursor.executemany(query, values)",
    ],
)
def test_bulk_operations(source):
    assert analyze(source) == []


def test_non_database_get():
    assert analyze("""
for key in keys:
    value = cache.get(key)
""") == []


def test_non_database_add():
    assert analyze("""
for item in items:
    values.add(item)
""") == []


def test_non_database_update():
    assert analyze("""
for item in items:
    data.update(item)
""") == []


def test_nested_loop_depth():
    result = analyze("""
for user in users:
    for order in orders:
        session.commit()
""")

    assert result[0].loop_depth == 2


def test_async_database_query():
    result = pattern_types("""
async def load():
    async for user in users:
        await session.get(User, user.id)
""")

    assert DatabasePatternType.N_PLUS_ONE in result


def test_comprehension_query():
    result = pattern_types("""
results = [
    session.get(User, user_id)
    for user_id in user_ids
]
""")

    assert DatabasePatternType.N_PLUS_ONE in result


def test_function_scope_isolation():
    assert analyze("""
for item in items:
    def commit_changes():
        session.commit()
""") == []


def test_while_condition_query():
    result = pattern_types("""
while session.query(User).first():
    process()
""")

    assert DatabasePatternType.N_PLUS_ONE in result


def test_loop_else_scope():
    assert analyze("""
for user in users:
    process(user)
else:
    session.commit()
""") == []


def test_multiple_patterns():
    result = pattern_types("""
for user in users:
    session.query(Order).all()
""")

    assert DatabasePatternType.N_PLUS_ONE in result

    assert (
        DatabasePatternType.UNBOUNDED_RETRIEVAL
        in result
    )


def test_deterministic_results():
    source = """
for user in users:
    session.add(user)
    session.commit()
"""

    assert analyze(source) == analyze(source)


def test_pattern_location():
    result = analyze(
        "for user in users:\n"
        "    session.commit()\n"
    )

    assert result[0].line_number == 2

    assert result[0].column == 4


def test_pattern_limit(monkeypatch):
    monkeypatch.setattr(
        "app.metrics.database_performance."
        "MAX_DATABASE_PATTERNS_PER_FILE",
        1,
    )

    with pytest.raises(
        RuntimeError,
        match="Database performance pattern limit",
    ):
        analyze(
            "for user in users:\n"
            "    session.add(user)\n"
            "    session.commit()\n"
        )
