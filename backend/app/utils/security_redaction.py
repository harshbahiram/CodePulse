from collections.abc import Iterable

from app.core.security_policy import REDACTED_SECRET


def redact_secret(value: str) -> str:

    if not isinstance(value, str):

        raise TypeError(
            "Secret value must be a string"
        )

    return REDACTED_SECRET


def redact_known_secrets(
    text: str,
    secrets: Iterable[str]
) -> str:

    if not isinstance(text, str):

        raise TypeError(
            "Text must be a string"
        )

    if isinstance(secrets, (str, bytes)):

        raise TypeError(
            "Secrets must be an iterable of strings"
        )

    unique_secrets = set()

    for secret in secrets:

        if not isinstance(secret, str):

            raise TypeError(
                "Secret values must be strings"
            )

        if secret:

            unique_secrets.add(secret)

    ordered_secrets = sorted(
        unique_secrets,
        key=lambda value: (-len(value), value)
    )

    for secret in ordered_secrets:

        text = text.replace(
            secret,
            REDACTED_SECRET
        )

    return text

