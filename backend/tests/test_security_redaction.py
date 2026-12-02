import pytest

from app.utils.security_redaction import (
    redact_secret,
    redact_known_secrets
)

from app.core.security_policy import (
    REDACTED_SECRET
)


def test_full_secret_redaction():

    assert redact_secret(
        "example-test-password"
    ) == REDACTED_SECRET


def test_empty_secret_redaction():

    assert redact_secret("") == REDACTED_SECRET


def test_invalid_secret_type():

    with pytest.raises(TypeError):

        redact_secret(123)


def test_known_secret_redaction():

    result = redact_known_secrets(
        "Password: example-password",

        ["example-password"]
    )

    assert result == (
        "Password: [REDACTED]"
    )


def test_multiple_secrets():

    result = redact_known_secrets(
        "First: secret-one Second: secret-two",

        ["secret-one", "secret-two"]
    )

    assert "secret-one" not in result

    assert "secret-two" not in result

    assert result.count(REDACTED_SECRET) == 2


def test_repeated_secret():

    result = redact_known_secrets(
        "test-secret test-secret",

        ["test-secret"]
    )

    assert result.count(REDACTED_SECRET) == 2


def test_overlapping_secrets():

    result = redact_known_secrets(
        "Value: long-test-secret",

        [
            "test-secret",
            "long-test-secret"
        ]
    )

    assert result == "Value: [REDACTED]"


def test_empty_secrets_ignored():

    result = redact_known_secrets(
        "Normal message",

        [""]
    )

    assert result == "Normal message"


def test_no_matching_secret():

    result = redact_known_secrets(
        "Normal message",

        ["different-value"]
    )

    assert result == "Normal message"


def test_invalid_text_type():

    with pytest.raises(TypeError):

        redact_known_secrets(
            123,

            ["secret"]
        )


def test_invalid_secret_collection():

    with pytest.raises(TypeError):

        redact_known_secrets(
            "Normal message",

            "secret"
        )


def test_invalid_secret_member():

    with pytest.raises(TypeError):

        redact_known_secrets(
            "Normal message",

            [123]
        )


def test_duplicate_secrets():

    result = redact_known_secrets(
        "Value: test-secret",

        [
            "test-secret",
            "test-secret"
        ]
    )

    assert result == "Value: [REDACTED]"