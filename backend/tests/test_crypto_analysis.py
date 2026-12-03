import ast

import pytest

from app.metrics.crypto_analysis import (
    CryptographyAnalyzer,
    CryptoIssueType,
    SecurityContextAnalyzer
)


def analyze(source):

    return CryptographyAnalyzer().analyze(
        ast.parse(source)
    )


@pytest.mark.parametrize(
    "source, expected",
    [
        (
            "import hashlib\n"
            "hashlib.md5(data)",
            CryptoIssueType.WEAK_MD5
        ),
        (
            "import hashlib\n"
            "hashlib.sha1(data)",
            CryptoIssueType.WEAK_SHA1
        ),
        (
            "import hashlib as h\n"
            "h.md5(data)",
            CryptoIssueType.WEAK_MD5
        ),
        (
            "from hashlib import sha1 as digest\n"
            "digest(data)",
            CryptoIssueType.WEAK_SHA1
        ),
        (
            "import hashlib\n"
            'hashlib.new("md5", data)',
            CryptoIssueType.WEAK_MD5
        ),
        (
            "import hashlib\n"
            'algorithm = "sha1"\n'
            "hashlib.new(algorithm, data)",
            CryptoIssueType.WEAK_SHA1
        ),
        (
            "import random\n"
            "otp = random.randint(100000, 999999)",
            CryptoIssueType.INSECURE_RANDOM
        ),
        (
            "import random\n"
            "sessionId = random.getrandbits(128)",
            CryptoIssueType.INSECURE_RANDOM
        ),
        (
            "from random import choice\n"
            "def generate_password():\n"
            "    return choice(characters)",
            CryptoIssueType.INSECURE_RANDOM
        ),
        (
            "from Crypto.Cipher import DES\n"
            "DES.new(key)",
            CryptoIssueType.WEAK_CIPHER
        ),
        (
            "from Crypto.Cipher import ARC4\n"
            "ARC4.new(key)",
            CryptoIssueType.WEAK_CIPHER
        ),
        (
            "from Crypto.Cipher import AES\n"
            "AES.new(key, AES.MODE_ECB)",
            CryptoIssueType.ECB_MODE
        ),
        (
            "from Crypto.Cipher import AES\n"
            "AES.new(key, mode=AES.MODE_ECB)",
            CryptoIssueType.ECB_MODE
        ),
        (
            "from Crypto.Cipher import AES\n"
            "AES.new(key, 1)",
            CryptoIssueType.ECB_MODE
        ),
        (
            "from Crypto.Cipher import AES\n"
            "mode = AES.MODE_ECB\n"
            "AES.new(key, mode)",
            CryptoIssueType.ECB_MODE
        ),
        (
            "from cryptography.hazmat.primitives.ciphers "
            "import modes\n"
            "modes.ECB()",
            CryptoIssueType.ECB_MODE
        ),
        (
            "from cryptography.hazmat.primitives "
            "import hashes\n"
            "hashes.MD5()",
            CryptoIssueType.WEAK_MD5
        )
    ]
)
def test_crypto_detection(source, expected):

    issues = analyze(source)

    assert len(issues) == 1

    assert issues[0].issue_type == expected


@pytest.mark.parametrize(
    "source",
    [
        "import hashlib\nhashlib.sha256(data)",

        "import hashlib\nhashlib.sha3_256(data)",

        "import hashlib\n"
        "hashlib.md5(data, usedforsecurity=False)",

        "import hashlib\n"
        'hashlib.new("sha1", usedforsecurity=False)',

        "import hashlib\n"
        "security = False\n"
        "hashlib.md5(data, usedforsecurity=security)",

        "import random\n"
        "dice = random.randint(1, 6)",

        "import random\n"
        "sample = random.choice(items)",

        "import secrets\n"
        "token = secrets.token_hex(32)",

        "from Crypto.Cipher import AES\n"
        "AES.new(key, AES.MODE_GCM)",

        "custom_object.md5(data)",

        "import hashlib\n"
        "hashlib = custom_object\n"
        "hashlib.md5(data)"
    ]
)
def test_no_crypto_issues(source):

    assert analyze(source) == []


@pytest.mark.parametrize(
    "name, expected",
    [
        ("access_token", True),
        ("sessionId", True),
        ("generatePassword", True),
        ("otp", True),
        ("monkey", False),
        ("random_sample", False)
    ]
)
def test_security_context_words(name, expected):

    assert (
        SecurityContextAnalyzer
        ._contains_security_word(name)
        == expected
    )


def test_empty_module():

    assert analyze("") == []


def test_invalid_ast():

    with pytest.raises(TypeError):

        CryptographyAnalyzer().analyze(
            ast.Constant(value=1)
        )