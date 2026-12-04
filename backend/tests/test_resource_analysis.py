import ast

import pytest

from app.metrics.resource_analysis import (
    ResourceAnalyzer,
    ResourcePatternType,
)

from app.core.performance_policy import (
    LARGE_ALLOCATION_THRESHOLD,
)


def analyze(source):
    return ResourceAnalyzer().analyze(
        ast.parse(source)
    )


def pattern_types(source):
    return {
        pattern.pattern_type
        for pattern in analyze(source)
    }


def test_empty_source():
    assert analyze("") == []


def test_unclosed_file():
    assert ResourcePatternType.UNCLOSED_FILE in (
        pattern_types("""
file = open("data.txt")
""")
    )


def test_explicit_file_cleanup():
    assert analyze("""
file = open("data.txt")
file.close()
""") == []


def test_context_managed_file():
    assert analyze("""
with open("data.txt") as file:
    data = file.read(1024)
""") == []


def test_try_finally_cleanup():
    assert analyze("""
file = open("data.txt")

try:
    process(file)
finally:
    file.close()
""") == []


def test_conditional_cleanup():
    assert ResourcePatternType.UNCLOSED_FILE in (
        pattern_types("""
file = open("data.txt")

if condition:
    file.close()
""")
    )


def test_cleanup_in_both_branches():
    assert analyze("""
file = open("data.txt")

if condition:
    file.close()
else:
    file.close()
""") == []


def test_resource_ownership_transfer():
    assert analyze("""
def create_file():
    file = open("data.txt")
    return file
""") == []


def test_resource_overwrite():
    result = analyze("""
file = open("first.txt")
file = open("second.txt")
file.close()
""")

    assert len(result) == 1

    assert result[0].pattern_type == (
        ResourcePatternType.UNCLOSED_FILE
    )


def test_deleted_resource():
    assert ResourcePatternType.UNCLOSED_FILE in (
        pattern_types("""
file = open("data.txt")
del file
""")
    )


@pytest.mark.parametrize(
    "module",
    ["sqlite3", "psycopg", "psycopg2", "pymysql"],
)
def test_unclosed_database_connection(module):
    source = f"""
import {module}

conn = {module}.connect("database")
"""

    assert (
        ResourcePatternType.UNCLOSED_CONNECTION
        in pattern_types(source)
    )


def test_closed_database_connection():
    assert analyze("""
import sqlite3

conn = sqlite3.connect("database.db")
conn.close()
""") == []


def test_sqlite_context_does_not_close():
    assert (
        ResourcePatternType.UNCLOSED_CONNECTION
        in pattern_types("""
import sqlite3

with sqlite3.connect("database.db") as conn:
    process(conn)
""")
    )


def test_sqlite_context_explicit_cleanup():
    assert analyze("""
import sqlite3

with sqlite3.connect("database.db") as conn:
    process(conn)

conn.close()
""") == []


@pytest.mark.parametrize(
    "module,factory",
    [
        ("requests", "Session"),
        ("httpx", "Client"),
        ("httpx", "AsyncClient"),
        ("aiohttp", "ClientSession"),
    ],
)
def test_unmanaged_http_client(module, factory):
    source = f"""
import {module}

client = {module}.{factory}()
"""

    assert (
        ResourcePatternType.UNMANAGED_HTTP_CLIENT
        in pattern_types(source)
    )


def test_closed_http_client():
    assert analyze("""
import requests

client = requests.Session()
client.close()
""") == []


def test_http_context_manager():
    assert analyze("""
import httpx

with httpx.Client() as client:
    process(client)
""") == []


def test_async_http_context_manager():
    assert analyze("""
import httpx

async def load():
    async with httpx.AsyncClient() as client:
        await client.get("https://example.com")
""") == []


def test_async_explicit_cleanup():
    assert analyze("""
import httpx

async def load():
    client = httpx.AsyncClient()
    await client.aclose()
""") == []


def test_import_alias():
    assert (
        ResourcePatternType.UNMANAGED_HTTP_CLIENT
        in pattern_types("""
import requests as rq

client = rq.Session()
""")
    )


def test_from_import_alias():
    assert (
        ResourcePatternType.UNCLOSED_CONNECTION
        in pattern_types("""
from sqlite3 import connect as create_connection

conn = create_connection("database.db")
""")
    )


def test_shadowed_open():
    assert analyze("""
def open(value):
    return value

result = open("test")
""") == []


def test_large_allocation():
    assert (
        ResourcePatternType.EXCESSIVE_ALLOCATION
        in pattern_types("""
values = [0] * 1000000
""")
    )


def test_small_allocation():
    assert analyze("""
values = [0] * 100
""") == []


def test_allocation_threshold():
    result = analyze(
        f"values = [0] * {LARGE_ALLOCATION_THRESHOLD}"
    )

    assert len(result) == 1

    assert result[0].observed_value == (
        LARGE_ALLOCATION_THRESHOLD
    )


def test_below_allocation_threshold():
    assert analyze(
        f"values = [0] * {LARGE_ALLOCATION_THRESHOLD - 1}"
    ) == []


def test_reversed_allocation():
    assert (
        ResourcePatternType.EXCESSIVE_ALLOCATION
        in pattern_types("""
values = 1000000 * [0]
""")
    )


def test_negative_allocation():
    assert analyze("""
values = [0] * -1000000
""") == []


def test_dynamic_allocation():
    assert analyze("""
values = [0] * count
""") == []


@pytest.mark.parametrize(
    "constructor",
    ["list", "tuple", "set", "dict"],
)
def test_redundant_collection_copy(constructor):
    source = (
        f"result = {constructor}"
        f"({constructor}(values))"
    )

    assert ResourcePatternType.REDUNDANT_COPY in (
        pattern_types(source)
    )


def test_single_collection_copy():
    assert analyze("""
result = list(values)
""") == []


def test_different_collection_constructors():
    assert analyze("""
result = list(set(values))
""") == []


def test_shadowed_collection_constructor():
    assert analyze("""
def list(values):
    return values

result = list(list(values))
""") == []


@pytest.mark.parametrize(
    "read_expression",
    [
        "file.read()",
        "file.read(-1)",
        "file.read(size=-1)",
    ],
)
def test_unbounded_file_read(read_expression):
    source = (
        'with open("data.txt") as file:\n'
        f'    data = {read_expression}\n'
    )

    assert ResourcePatternType.FULL_FILE_READ in (
        pattern_types(source)
    )


def test_bounded_file_read():
    assert analyze("""
with open("data.txt") as file:
    data = file.read(4096)
""") == []


def test_file_iteration():
    assert analyze("""
with open("data.txt") as file:
    for line in file:
        process(line)
""") == []


def test_unknown_read_receiver():
    assert analyze("""
result = service.read()
""") == []


def test_function_scope_isolation():
    result = analyze("""
def first():
    file = open("data.txt")

def second():
    file = open("other.txt")
    file.close()
""")

    assert len(result) == 1

    assert result[0].pattern_type == (
        ResourcePatternType.UNCLOSED_FILE
    )


def test_pattern_location():
    result = analyze(
        'file = open("data.txt")\n'
    )

    assert result[0].line_number == 1
    assert result[0].column == 7


def test_deterministic_results():
    source = """
import requests

file = open("data.txt")
client = requests.Session()
values = [0] * 1000000
"""

    assert analyze(source) == analyze(source)


def test_pattern_limit(monkeypatch):
    monkeypatch.setattr(
        "app.metrics.resource_analysis."
        "MAX_RESOURCE_PATTERNS_PER_FILE",
        1,
    )

    with pytest.raises(
        RuntimeError,
        match="Resource analysis pattern limit",
    ):
        analyze(
            'first = open("first.txt")\n'
            'second = open("second.txt")\n'
        )

@pytest.mark.parametrize(
    ("factory", "method"),
    [("httpx.AsyncClient", "aclose"), ("aiohttp.ClientSession", "close")],
)
def test_async_cleanup_requires_await(factory, method):
    module = factory.split(".")[0]
    setup = f"import {module}\nasync def run():\n    client = {factory}()\n"
    assert pattern_types(setup + f"    client.{method}()") == {
        ResourcePatternType.UNMANAGED_HTTP_CLIENT
    }
    assert analyze(setup + f"    await client.{method}()") == []


@pytest.mark.parametrize("cleanup", [
    "for item in items:\n    handle.close()",
    "try:\n    use(handle)\nexcept ValueError:\n    handle.close()",
    "callback = lambda: handle.close()",
    "handle.aclose()",
])
def test_conditional_or_deferred_cleanup(cleanup):
    assert pattern_types("handle = open(path)\n" + cleanup) == {
        ResourcePatternType.UNCLOSED_FILE
    }


def test_both_branch_acquisitions_keep_their_locations():
    source = "if flag:\n    f = open(a)\nelse:\n    f = open(b)"
    assert [p.line_number for p in analyze(source)] == [2, 4]


def test_existing_handle_used_as_context_manager():
    assert pattern_types("f = open(path)\nwith f as stream:\n    stream.read()") == {
        ResourcePatternType.FULL_FILE_READ
    }


def test_transaction_context_requires_cleanup():
    assert pattern_types("import psycopg2\nwith psycopg2.connect() as db:\n    pass") == {
        ResourcePatternType.UNCLOSED_CONNECTION
    }


def test_sibling_scopes_do_not_leak_aliases_or_shadow_builtins():
    result = analyze("""
def first(open):
    from sqlite3 import connect as factory
    f = open(path)
    conn = factory()

def second():
    f = open(path)
    conn = factory()
""")
    assert [(p.pattern_type, p.line_number) for p in result] == [
        (ResourcePatternType.UNCLOSED_CONNECTION, 5),
        (ResourcePatternType.UNCLOSED_FILE, 8),
    ]
