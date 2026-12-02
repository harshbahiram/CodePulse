import ast

import pytest

from app.metrics.code_normalizer import (
    CodeNormalizer,
    NormalizationLimitError
)


def fingerprint(source):

    node = ast.parse(source).body[0]

    return CodeNormalizer().fingerprint(node)


def test_identical_code():

    assert fingerprint("x = 1") == (
        fingerprint("x = 1")
    )


def test_whitespace_ignored():

    assert fingerprint("x = 1") == (
        fingerprint("x=1")
    )


def test_comments_ignored():

    assert fingerprint("x = 1") == (
        fingerprint("x = 1 # comment")
    )


def test_line_numbers_ignored():

    assert fingerprint("x = 1") == (
        fingerprint("\n\nx = 1")
    )


def test_identifier_preserved():

    assert fingerprint("x = 1") != (
        fingerprint("y = 1")
    )


def test_literal_preserved():

    assert fingerprint("x = 1") != (
        fingerprint("x = 2")
    )


def test_operator_preserved():

    assert fingerprint("x = a + b") != (
        fingerprint("x = a - b")
    )


def test_fingerprint_length():

    assert len(fingerprint("x = 1")) == 64


def test_block_fingerprint_order():

    normalizer = CodeNormalizer()

    first = fingerprint("x = 1")

    second = fingerprint("y = 2")

    assert normalizer.fingerprint_block([
        first,
        second
    ]) != normalizer.fingerprint_block([
        second,
        first
    ])


def test_invalid_node():

    with pytest.raises(TypeError):

        CodeNormalizer().normalize("invalid")


def test_normalization_limit(monkeypatch):

    monkeypatch.setattr(
        "app.metrics.code_normalizer."
        "MAX_NORMALIZED_STATEMENT_BYTES",
        1
    )

    with pytest.raises(
        NormalizationLimitError
    ):

        fingerprint("x = 1")