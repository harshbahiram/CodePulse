import pytest
from pydantic import ValidationError

from app.core.config import Settings


@pytest.mark.parametrize(
    ("value", "expected"), [("release", False), ("false", False), ("true", True)]
)
def test_debug_environment(monkeypatch, value, expected):
    monkeypatch.setenv("DEBUG", value)
    assert Settings().DEBUG is expected


def test_reject_unknown_debug_mode(monkeypatch):
    monkeypatch.setenv("DEBUG", "unsupported")
    with pytest.raises(ValidationError):
        Settings()
