import json
import os
import subprocess
import sys
import tempfile

from dataclasses import dataclass
from pathlib import Path

from app.core.security_policy import (
    BANDIT_TIMEOUT_SECONDS,
    MAX_BANDIT_FILES,
    MAX_BANDIT_FILE_BYTES,
    MAX_BANDIT_TOTAL_BYTES,
    MAX_BANDIT_OUTPUT_BYTES
)

from app.integrations.bandit.exceptions import (
    BanditExecutionError,
    BanditTimeoutError,
    BanditOutputError,
    BanditWorkspaceError
)


@dataclass(frozen=True, slots=True)
class BanditExecutionResult:

    payload: dict

    file_mapping: dict[str, str]

    return_code: int

class BanditRunner:

    def __init__(
        self,
        timeout: int = BANDIT_TIMEOUT_SECONDS
    ):

        if timeout <= 0:

            raise ValueError(
                "Timeout must be positive"
            )

        self.timeout = timeout

    @staticmethod
    def _validate_sources(sources):

        if len(sources) > MAX_BANDIT_FILES:

            raise BanditWorkspaceError(
                "Bandit file limit exceeded"
            )

        total_bytes = 0

        for source in sources.values():

            if not isinstance(source, str):

                raise BanditWorkspaceError(
                    "Invalid source content"
                )

            try:

                size = len(source.encode("utf-8"))

            except UnicodeError:

                raise BanditWorkspaceError(
                    "Invalid source encoding"
                ) from None

            if size > MAX_BANDIT_FILE_BYTES:

                raise BanditWorkspaceError(
                    "Bandit source size limit exceeded"
                )

            total_bytes += size

        if total_bytes > MAX_BANDIT_TOTAL_BYTES:

            raise BanditWorkspaceError(
                "Bandit total source limit exceeded"
            )

    @staticmethod
    def _create_workspace(workspace, sources):

        source_directory = workspace / "sources"

        source_directory.mkdir()

        mapping = {}

        for index, (original_path, source) in enumerate(
            sorted(sources.items()),
            start=1
        ):

            filename = f"source_{index:05d}.py"

            destination = source_directory / filename

            destination.write_text(
                source,
                encoding="utf-8",
                newline=""
            )

            mapping[filename] = original_path

        return source_directory, mapping

    @staticmethod
    def _build_environment(workspace):

        allowed_variables = {
            "SYSTEMROOT",
            "WINDIR",
            "PATH",
            "SYSTEMDRIVE"
        }

        environment = {

            key: value

            for key, value in os.environ.items()

            if key.upper() in allowed_variables
        }

        environment["TEMP"] = str(workspace)

        environment["TMP"] = str(workspace)

        environment["TMPDIR"] = str(workspace)

        return environment

    def _execute(
        self,
        workspace,
        source_directory,
        output_path
    ):

        command = [
            sys.executable,
            "-I",
            "-m",
            "bandit",
            "-r",
            str(source_directory),
            "-f",
            "json",
            "-o",
            str(output_path),
            "--ignore-nosec",
            "-q"
        ]

        try:

            completed = subprocess.run(
                command,

                cwd=str(workspace),

                env=self._build_environment(
                    workspace
                ),

                stdin=subprocess.DEVNULL,

                stdout=subprocess.DEVNULL,

                stderr=subprocess.DEVNULL,

                timeout=self.timeout,

                shell=False,

                check=False
            )

        except subprocess.TimeoutExpired:

            raise BanditTimeoutError(
                "Bandit scan timed out"
            ) from None

        except OSError:

            raise BanditExecutionError(
                "Unable to execute Bandit"
            ) from None

        if completed.returncode not in {0, 1}:

            raise BanditExecutionError(
                "Bandit execution failed"
            )

        return completed.returncode

    @staticmethod
    def _read_output(output_path):

        if not output_path.is_file():

            raise BanditOutputError(
                "Bandit output is missing"
            )

        if output_path.stat().st_size > (
            MAX_BANDIT_OUTPUT_BYTES
        ):

            raise BanditOutputError(
                "Bandit output size limit exceeded"
            )

        try:

            with output_path.open("rb") as file:

                raw = file.read(
                    MAX_BANDIT_OUTPUT_BYTES + 1
                )

            if len(raw) > MAX_BANDIT_OUTPUT_BYTES:

                raise BanditOutputError(
                    "Bandit output size limit exceeded"
                )

            payload = json.loads(
                raw.decode("utf-8")
            )

        except (
            UnicodeError,
            json.JSONDecodeError,
            RecursionError
        ):

            raise BanditOutputError(
                "Bandit returned invalid JSON"
            ) from None

        if not isinstance(payload, dict):

            raise BanditOutputError(
                "Invalid Bandit output structure"
            )

        if not isinstance(
            payload.get("results"),
            list
        ):

            raise BanditOutputError(
                "Bandit results are missing"
            )

        if not isinstance(
            payload.get("errors"),
            list
        ):

            raise BanditOutputError(
                "Bandit error information is missing"
            )

        return payload

    def run(
        self,
        sources: dict[str, str]
    ) -> BanditExecutionResult:

        self._validate_sources(sources)

        if not sources:

            return BanditExecutionResult(
                payload={
                    "results": [],
                    "errors": []
                },

                file_mapping={},

                return_code=0
            )

        try:

            with tempfile.TemporaryDirectory(
                prefix="codepulse_bandit_"
            ) as directory:

                workspace = Path(directory)

                source_directory, mapping = (
                    self._create_workspace(
                        workspace,
                        sources
                    )
                )

                output_path = workspace / "report.json"

                return_code = self._execute(
                    workspace,
                    source_directory,
                    output_path
                )

                payload = self._read_output(
                    output_path
                )

                return BanditExecutionResult(
                    payload=payload,

                    file_mapping=mapping,

                    return_code=return_code
                )

        except OSError:

            raise BanditWorkspaceError(
                "Bandit workspace operation failed"
            ) from None

