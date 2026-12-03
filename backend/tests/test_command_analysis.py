import ast

import pytest

from app.metrics.command_analysis import (
    CommandExpressionAnalyzer,
    CommandExecutionAnalyzer,
    CommandConstructionType,
    ShellMode
)


@pytest.mark.parametrize(
    "source, expected",
    [
        (
            '"git status"',
            CommandConstructionType.STATIC_STRING
        ),
        (
            '["git", "status"]',
            CommandConstructionType.STATIC_ARGUMENT_LIST
        ),
        (
            '["echo", value]',
            CommandConstructionType.DYNAMIC_ARGUMENT_LIST
        ),
        (
            'f"echo {value}"',
            CommandConstructionType.F_STRING
        ),
        (
            '"echo " + value',
            CommandConstructionType.CONCATENATION
        ),
        (
            '"echo {}".format(value)',
            CommandConstructionType.FORMATTING
        ),
        (
            '"echo %s" % value',
            CommandConstructionType.FORMATTING
        ),
        (
            "command",
            CommandConstructionType.DYNAMIC
        )
    ]
)
def test_command_classification(source, expected):

    expression = ast.parse(
        source,
        mode="eval"
    ).body

    assert (
        CommandExpressionAnalyzer.classify(expression)
        == expected
    )


def analyze(source):

    return CommandExecutionAnalyzer().analyze(
        ast.parse(source)
    )


@pytest.mark.parametrize(
    "source, expected",
    [
        (
            "import os\nos.system(command)",
            ShellMode.IMPLICIT
        ),
        (
            "import os\nos.popen(command)",
            ShellMode.IMPLICIT
        ),
        (
            "import subprocess\n"
            "subprocess.run(command, shell=True)",
            ShellMode.ENABLED
        ),
        (
            "import subprocess\n"
            "subprocess.run(command, shell=False)",
            ShellMode.DISABLED
        ),
        (
            "import subprocess\n"
            "subprocess.run(command)",
            ShellMode.DISABLED
        ),
        (
            "import subprocess\n"
            "subprocess.run(command, shell=flag)",
            ShellMode.UNKNOWN
        ),
        (
            "import subprocess\n"
            "subprocess.run(command, **options)",
            ShellMode.UNKNOWN
        ),
        (
            "import subprocess\n"
            "subprocess.getoutput(command)",
            ShellMode.IMPLICIT
        )
    ]
)
def test_shell_modes(source, expected):

    executions = analyze(source)

    assert len(executions) == 1

    assert executions[0].shell_mode == expected


def test_import_alias():

    executions = analyze(
        "import subprocess as sp\n"
        "sp.run(command, shell=True)"
    )

    assert executions[0].function_name == (
        "subprocess.run"
    )


def test_from_import_alias():

    executions = analyze(
        "from os import system as run_command\n"
        "run_command(command)"
    )

    assert executions[0].function_name == (
        "os.system"
    )


def test_assigned_command():

    executions = analyze(
        "import subprocess\n"
        'command = f"echo {value}"\n'
        "subprocess.run(command, shell=True)"
    )

    assert executions[0].construction_type == (
        CommandConstructionType.F_STRING
    )


def test_assigned_shell_configuration():

    executions = analyze(
        "import subprocess\n"
        "enabled = True\n"
        "subprocess.run(command, shell=enabled)"
    )

    assert executions[0].shell_mode == (
        ShellMode.ENABLED
    )


def test_positional_shell_configuration():

    executions = analyze(
        "import subprocess\n"
        "subprocess.Popen(command, 0, None, None, "
        "None, None, None, True, True)"
    )

    assert executions[0].shell_mode == (
        ShellMode.ENABLED
    )


def test_shadowed_import():

    executions = analyze(
        "import os\n"
        "os = custom_object\n"
        "os.system(command)"
    )

    assert executions == []


def test_unrelated_function():

    assert analyze(
        "worker.run(command)"
    ) == []


def test_missing_argument():

    assert analyze(
        "import os\nos.system()"
    ) == []


def test_empty_module():

    assert analyze("") == []


def test_invalid_ast():

    with pytest.raises(TypeError):

        CommandExecutionAnalyzer().analyze(
            ast.Constant(value=1)
        )