"""Isolated PostgreSQL for migration and API integration tests."""
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess

import pytest
from sqlalchemy import URL, create_engine
from sqlalchemy.engine import make_url

from app.core.config import settings


def pg_bin(name):
    path = shutil.which(name)
    if path:
        return path
    if os.name == "nt":
        root = Path(os.environ["ProgramFiles"]) / "PostgreSQL"
        matches = sorted(root.glob(f"*/bin/{name}.exe"), reverse=True)
    else:
        matches = sorted(Path("/usr/lib/postgresql").glob(f"*/bin/{name}"), reverse=True)
    if not matches:
        pytest.fail("Set CODEPULSE_TEST_DATABASE_URL or install PostgreSQL server tools")
    return str(matches[0])


@pytest.fixture(scope="session")
def test_database(tmp_path_factory):
    configured = os.getenv("CODEPULSE_TEST_DATABASE_URL")
    if configured:
        url = make_url(configured)
        if url.get_backend_name() != "postgresql" or url.database == settings.DB_NAME:
            pytest.fail("Integration tests require a separate PostgreSQL database")
        engine = create_engine(url)
        try:
            yield engine
        finally:
            engine.dispose()
        return
    root = tmp_path_factory.mktemp("codepulse-postgres")
    data = root / "cluster"
    password = secrets.token_urlsafe(32)
    password_file = root / "initdb-password"
    try:
        with os.fdopen(os.open(password_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as stream:
            stream.write(password + "\n")
        setup = subprocess.run([pg_bin("initdb"), "-D", str(data), "-U", "test_admin", "--encoding=UTF8",
                                "--no-locale", "--auth=scram-sha-256", "--pwfile", str(password_file)],
                               text=True, capture_output=True, timeout=90)
    finally:
        password_file.unlink(missing_ok=True)
    if setup.returncode:
        pytest.fail(setup.stderr.replace(password, "[redacted]"))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    ctl = [pg_bin("pg_ctl"), "-D", str(data)]
    engine = create_engine(URL.create("postgresql+psycopg", username="test_admin", password=password,
                                      host="127.0.0.1", port=port, database="postgres"))
    try:
        # On Windows the detached server inherits pipe handles; use file handles
        # so pg_ctl completion never depends on the server closing its output.
        with (root / "control.log").open("wb") as log:
            subprocess.run([*ctl, "-w", "-l", str(root / "postgres.log"), "-o",
                            f"-h 127.0.0.1 -p {port}", "start"], check=True, stdin=subprocess.DEVNULL,
                           stdout=log, stderr=subprocess.STDOUT, timeout=90)
        yield engine
    finally:
        engine.dispose()
        if (data / "postmaster.pid").is_file():
            subprocess.run([*ctl, "-w", "-m", "fast", "stop"], check=True, capture_output=True, timeout=90)
