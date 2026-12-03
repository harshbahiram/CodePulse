import json
import subprocess

from pathlib import Path
from unittest.mock import patch

import pytest

from app.integrations.bandit.runner import (
    BanditRunner
)

from app.integrations.bandit.exceptions import (
    BanditTimeoutError,
    BanditExecutionError,
    BanditOutputError,
    BanditWorkspaceError
)


def test_empty_sources():

    result = BanditRunner().run({})

    assert result.payload["results"] == []

    assert result.file_mapping == {}


def test_invalid_timeout():

    with pytest.raises(ValueError):

        BanditRunner(timeout=0)


def test_successful_execution():

    workspace_paths = []

    def fake_run(command, **kwargs):

        output = Path(
            command[command.index("-o") + 1]
        )

        workspace_paths.append(output.parent)

        output.write_text(
            json.dumps({
                "results": [],
                "errors": []
            }),

            encoding="utf-8"
        )

        assert kwargs["shell"] is False

        assert "-I" in command

        assert "--ignore-nosec" in command

        assert kwargs["timeout"] == 60

        return subprocess.CompletedProcess(
            command,
            0
        )

    with patch(
        "app.integrations.bandit.runner.subprocess.run",

        side_effect=fake_run
    ):

        result = BanditRunner().run({
            "app/main.py": "print('hello')"
        })

    assert result.file_mapping == {
        "source_00001.py": "app/main.py"
    }

    assert not workspace_paths[0].exists()


def test_timeout():

    with patch(
        "app.integrations.bandit.runner.subprocess.run",

        side_effect=subprocess.TimeoutExpired(
            cmd="bandit",
            timeout=60
        )
    ):

        with pytest.raises(BanditTimeoutError):

            BanditRunner().run({
                "main.py": "pass"
            })


def test_execution_failure():

    with patch(
        "app.integrations.bandit.runner.subprocess.run",

        return_value=subprocess.CompletedProcess(
            ["bandit"],
            2
        )
    ):

        with pytest.raises(BanditExecutionError):

            BanditRunner().run({
                "main.py": "pass"
            })


def test_missing_output():

    with patch(
        "app.integrations.bandit.runner.subprocess.run",

        return_value=subprocess.CompletedProcess(
            ["bandit"],
            0
        )
    ):

        with pytest.raises(BanditOutputError):

            BanditRunner().run({
                "main.py": "pass"
            })


def test_invalid_json(tmp_path):

    output = tmp_path / "report.json"

    output.write_text(
        "invalid json",
        encoding="utf-8"
    )

    with pytest.raises(BanditOutputError):

        BanditRunner._read_output(output)


def test_invalid_output_structure(tmp_path):

    output = tmp_path / "report.json"

    output.write_text(
        "{}",
        encoding="utf-8"
    )

    with pytest.raises(BanditOutputError):

        BanditRunner._read_output(output)


def test_environment_secret_exclusion(monkeypatch, tmp_path):

    monkeypatch.setenv(
        "GITHUB_TOKEN",
        "synthetic-test-token"
    )

    monkeypatch.setenv(
        "DB_PASSWORD",
        "synthetic-test-password"
    )

    environment = BanditRunner._build_environment(
        tmp_path
    )

    assert "GITHUB_TOKEN" not in environment

    assert "DB_PASSWORD" not in environment


def test_source_size_limit():

    with pytest.raises(BanditWorkspaceError):

        BanditRunner().run({
            "main.py": "x" * (256 * 1024 + 1)
        })


def test_real_bandit_execution():

    result = BanditRunner().run({
        "main.py": "eval(user_input)"
    })

    assert result.return_code == 1

    assert any(
        issue["test_id"] == "B307"

        for issue in result.payload["results"]
    )