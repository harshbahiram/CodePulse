import ast
import textwrap

import pytest

from app.analyzers.performance.performance_analyzer import PerformanceAnalyzer
from app.metrics.blocking_analysis import BlockingCallVisitor
from test_code_quality_analyzer import make_context


def scan(source):
    report = PerformanceAnalyzer().analyze(make_context({"app/task.py": textwrap.dedent(source)}))
    assert report.status.value == "success"
    return [f for f in report.findings if f.performance.dimension.value == "asynchronous"]


@pytest.mark.parametrize(("imports", "operation", "expected"), [
    ("from time import sleep as pause", "pause(1)", "PERF-018"),
    ("import requests as r", "r.get(url)", "PERF-019"),
    ("import subprocess", "subprocess.run(args)", "PERF-020"),
    ("from pathlib import Path as P", "P(path).read_bytes()", "PERF-021"),
    ("import sqlite3", "sqlite3.connect(path).cursor().fetchall()", "PERF-022"),
    ("import threading", "threading.Event().wait()", "PERF-023"),
])
def test_async_rules(imports, operation, expected):
    source = f"{imports}\nasync def job():\n    {operation}"
    findings = scan(source)
    assert {f.rule_id for f in findings} == {expected}
    assert all(f.location.start_line == 3 for f in findings)
    assert [f.fingerprint for f in findings] == [f.fingerprint for f in scan(source)]


def test_async_equivalents_scopes_and_offloaded_callbacks():
    assert scan("""
        import asyncio
        import httpx
        import time
        def sync():
            time.sleep(1)
        async def job():
            def nested():
                time.sleep(1)
            await asyncio.sleep(1)
            await asyncio.to_thread(time.sleep, 1)
            await loop.run_in_executor(None, lambda: time.sleep(1))
            async with httpx.AsyncClient() as client:
                await client.get(url)
        async def shadowed(time, open):
            time.sleep(1)
            open(path)
    """) == []


def test_eager_arguments_and_comprehensions():
    findings = scan("""
        import asyncio, time
        async def job():
            await asyncio.to_thread(worker, time.sleep(1))
            [time.sleep(2) async for row in rows]
            [time.sleep(3) for time in objects]
            time.sleep(4)
    """)
    assert sorted(f.location.start_line for f in findings) == [4, 5, 7]


def test_synchronous_client_and_nested_defaults():
    findings = scan("""
        import asyncio, httpx, time
        async def job():
            with httpx.Client() as client:
                client.get("private-test-location")
            def nested(delay=time.sleep(1)):
                time.sleep(2)
    """)
    assert {f.rule_id for f in findings} == {"PERF-018", "PERF-019"}
    assert all("private-test-location" not in f.model_dump_json() for f in findings)


def test_analysis_budget(monkeypatch):
    monkeypatch.setattr("app.metrics.blocking_analysis.MAX_PERFORMANCE_AST_NODES", 2)
    with pytest.raises(ValueError, match="node limit"):
        BlockingCallVisitor({"time.sleep"}).visit(ast.parse("import time\ntime.sleep(0)"))
