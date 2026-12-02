import pytest

from app.utils.entropy import (
    calculate_shannon_entropy
)


@pytest.mark.parametrize(
    "value, expected",
    [
        ("", 0.0),

        ("a", 0.0),

        ("aaaaaaaa", 0.0),

        ("abababab", 1.0),

        ("abcd", 2.0),

        ("abcdefgh", 3.0),

        ("abcdefghijklmnop", 4.0)
    ]
)
def test_entropy(value, expected):

    assert calculate_shannon_entropy(
        value
    ) == pytest.approx(expected)


def test_entropy_order_independent():

    assert calculate_shannon_entropy(
        "abcd"
    ) == calculate_shannon_entropy(
        "dcba"
    )


def test_invalid_entropy_input():

    with pytest.raises(TypeError):

        calculate_shannon_entropy(123)