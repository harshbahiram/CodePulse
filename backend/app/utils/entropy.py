import math

from collections import Counter


def calculate_shannon_entropy(value: str) -> float:

    if not isinstance(value, str):

        raise TypeError(
            "Entropy input must be a string"
        )

    if not value:

        return 0.0

    length = len(value)

    frequencies = Counter(value)

    entropy = 0.0

    for count in frequencies.values():

        probability = count / length

        entropy -= (
            probability * math.log2(probability)
        )

    return round(entropy, 4)