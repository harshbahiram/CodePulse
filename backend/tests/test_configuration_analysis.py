import ast

import pytest

from app.metrics.configuration_analysis import (
    ConfigurationAnalyzer,
    ConfigurationIssueType
)


def analyze(source):

    return ConfigurationAnalyzer().analyze(
        ast.parse(source)
    )


@pytest.mark.parametrize(
    "source, expected",
    [
        (
            "import pickle\npickle.loads(data)",
            ConfigurationIssueType.UNSAFE_PICKLE
        ),
        (
            "import pickle\npickle.load(file)",
            ConfigurationIssueType.UNSAFE_PICKLE
        ),
        (
            "import pickle as p\np.loads(data)",
            ConfigurationIssueType.UNSAFE_PICKLE
        ),
        (
            "from pickle import loads as deserialize\n"
            "deserialize(data)",
            ConfigurationIssueType.UNSAFE_PICKLE
        ),
        (
            "import dill\ndill.loads(data)",
            ConfigurationIssueType.UNSAFE_PICKLE
        ),
        (
            "import yaml\nyaml.unsafe_load(data)",
            ConfigurationIssueType.UNSAFE_YAML
        ),
        (
            "import yaml\n"
            "yaml.load(data, Loader=yaml.Loader)",
            ConfigurationIssueType.UNSAFE_YAML
        ),
        (
            "import yaml as y\n"
            "y.load(data, Loader=y.UnsafeLoader)",
            ConfigurationIssueType.UNSAFE_YAML
        ),
        (
            "import yaml\n"
            "from yaml import UnsafeLoader as Loader\n"
            "yaml.load(data, Loader=Loader)",
            ConfigurationIssueType.UNSAFE_YAML
        ),
        (
            "import requests\n"
            "requests.get(url, verify=False)",
            ConfigurationIssueType.DISABLED_SSL
        ),
        (
            "import requests\n"
            "verify = False\n"
            "requests.get(url, verify=verify)",
            ConfigurationIssueType.DISABLED_SSL
        ),
        (
            "import httpx\n"
            "httpx.Client(verify=False)",
            ConfigurationIssueType.DISABLED_SSL
        ),
        (
            "import ssl\n"
            "ssl._create_unverified_context()",
            ConfigurationIssueType.DISABLED_SSL
        ),
        (
            "from fastapi import FastAPI\n"
            "app = FastAPI(debug=True)",
            ConfigurationIssueType.DEBUG_ENABLED
        ),
        (
            "from django.conf import settings\n"
            "settings.configure(DEBUG=True)",
            ConfigurationIssueType.DEBUG_ENABLED
        ),
        (
            "from lxml import etree\n"
            "etree.XMLParser(resolve_entities=True)",
            ConfigurationIssueType.UNSAFE_XML
        ),
        (
            "import tempfile\n"
            "tempfile.mktemp()",
            ConfigurationIssueType.INSECURE_TEMP_FILE
        ),
        (
            "from tempfile import mktemp as create_name\n"
            "create_name()",
            ConfigurationIssueType.INSECURE_TEMP_FILE
        )
    ]
)
def test_configuration_detection(source, expected):

    issues = analyze(source)

    assert len(issues) == 1

    assert issues[0].issue_type == expected


@pytest.mark.parametrize(
    "source",
    [
        "import json\njson.loads(data)",

        "import yaml\nyaml.safe_load(data)",

        "import yaml\n"
        "yaml.load(data, Loader=yaml.SafeLoader)",

        "import yaml\n"
        "yaml.load(data, Loader=yaml.CSafeLoader)",

        "import requests\n"
        "requests.get(url, verify=True)",

        "import requests\nrequests.get(url)",

        "import requests\n"
        "requests.get(url, verify=configuration)",

        "import httpx\nhttpx.Client(verify=True)",

        "import ssl\nssl.create_default_context()",

        "from fastapi import FastAPI\n"
        "app = FastAPI(debug=False)",

        "from fastapi import FastAPI\n"
        "app = FastAPI()",

        "from lxml import etree\n"
        "etree.XMLParser(resolve_entities=False)",

        "import tempfile\ntempfile.mkstemp()",

        "import tempfile\n"
        "tempfile.NamedTemporaryFile()",

        "custom_object.loads(data)",

        "import pickle\n"
        "pickle = custom_object\n"
        "pickle.loads(data)"
    ]
)
def test_no_configuration_issues(source):

    assert analyze(source) == []


def test_empty_module():

    assert analyze("") == []


def test_invalid_ast():

    with pytest.raises(TypeError):

        ConfigurationAnalyzer().analyze(
            ast.Constant(value=1)
        )