import ast
import re

from dataclasses import dataclass
from enum import Enum

from app.core.security_policy import (
    WEAK_HASH_ALGORITHMS,
    INSECURE_RANDOM_FUNCTIONS,
    SECURITY_RANDOM_CONTEXT_WORDS,
    WEAK_CIPHER_FUNCTIONS,
    ECB_MODE_CONSTRUCTORS,
    PYCRYPTODOME_AES_FUNCTIONS
)

from app.metrics.call_discovery import (
    FunctionCallDiscovery,
    CallResolution,
    get_call_argument
)

from app.metrics.assignment_tracking import (
    AssignmentTracker
)


class CryptoIssueType(str, Enum):

    WEAK_MD5 = "weak_md5"

    WEAK_SHA1 = "weak_sha1"

    INSECURE_RANDOM = "insecure_random"

    WEAK_CIPHER = "weak_cipher"

    ECB_MODE = "ecb_mode"


@dataclass(frozen=True, slots=True)
class CryptoIssue:

    node: ast.Call

    issue_type: CryptoIssueType

    function_name: str

    algorithm: str

class SecurityContextAnalyzer:

    @staticmethod
    def _contains_security_word(name: str) -> bool:

        normalized = re.sub(
            r"([a-z0-9])([A-Z])",
            r"\1_\2",
            name
        ).lower()

        words = set(
            re.findall(r"[a-z0-9]+", normalized)
        )

        return bool(
            words & SECURITY_RANDOM_CONTEXT_WORDS
        )

    @staticmethod
    def build_parent_map(tree: ast.Module):

        return {
            child: parent

            for parent in ast.walk(tree)

            for child in ast.iter_child_nodes(parent)
        }

    def is_security_sensitive(
        self,
        node: ast.AST,
        parents: dict
    ) -> bool:

        current = node

        while current in parents:

            parent = parents[current]

            if isinstance(parent, ast.Assign):

                for target in parent.targets:

                    if isinstance(target, ast.Name):

                        if self._contains_security_word(
                            target.id
                        ):

                            return True

                    elif isinstance(target, ast.Attribute):

                        if self._contains_security_word(
                            target.attr
                        ):

                            return True

            elif isinstance(parent, ast.AnnAssign):

                target = parent.target

                if isinstance(target, ast.Name):

                    if self._contains_security_word(
                        target.id
                    ):

                        return True

                elif isinstance(target, ast.Attribute):

                    if self._contains_security_word(
                        target.attr
                    ):

                        return True

            elif isinstance(parent, ast.keyword):

                if (
                    parent.arg
                    and self._contains_security_word(
                        parent.arg
                    )
                ):

                    return True

            elif isinstance(parent, (
                ast.FunctionDef,
                ast.AsyncFunctionDef
            )):

                return self._contains_security_word(
                    parent.name
                )

            elif isinstance(parent, (
                ast.ClassDef,
                ast.Lambda
            )):

                return False

            current = parent

        return False

class HashAlgorithmAnalyzer:

    @staticmethod
    def analyze(
        function_name,
        call,
        bindings
    ) -> CryptoIssueType | None:

        algorithm = None

        if function_name == "hashlib.md5":

            algorithm = "md5"

        elif function_name == "hashlib.sha1":

            algorithm = "sha1"

        elif function_name == "hashlib.new":

            argument = get_call_argument(
                call,
                position=0,
                keyword="name"
            )

            if argument is not None:

                expression = AssignmentTracker.resolve(
                    argument,
                    bindings
                )

                if (
                    isinstance(expression, ast.Constant)
                    and isinstance(expression.value, str)
                ):

                    algorithm = (
                        expression.value.lower()
                        .replace("-", "")
                    )

        elif function_name == (
            "cryptography.hazmat.primitives.hashes.MD5"
        ):

            algorithm = "md5"

        elif function_name == (
            "cryptography.hazmat.primitives.hashes.SHA1"
        ):

            algorithm = "sha1"

        elif function_name in {
            "Crypto.Hash.MD5.new",
            "Cryptodome.Hash.MD5.new"
        }:

            algorithm = "md5"

        elif function_name in {
            "Crypto.Hash.SHA1.new",
            "Cryptodome.Hash.SHA1.new"
        }:

            algorithm = "sha1"

        if algorithm not in WEAK_HASH_ALGORITHMS:

            return None

        if function_name.startswith("hashlib."):

            for keyword in call.keywords:

                if keyword.arg == "usedforsecurity":

                    expression = AssignmentTracker.resolve(
                        keyword.value,
                        bindings
                    )

                    if (
                        isinstance(expression, ast.Constant)
                        and expression.value is False
                    ):

                        return None

        if algorithm == "md5":

            return CryptoIssueType.WEAK_MD5

        return CryptoIssueType.WEAK_SHA1

class EncryptionModeAnalyzer:

    @staticmethod
    def analyze(
        function_name,
        call,
        bindings
    ) -> bool:

        if function_name in ECB_MODE_CONSTRUCTORS:

            return True

        if function_name not in PYCRYPTODOME_AES_FUNCTIONS:

            return False

        argument = get_call_argument(
            call,
            position=1,
            keyword="mode"
        )

        if argument is None:

            return False

        expression = AssignmentTracker.resolve(
            argument,
            bindings
        )

        if isinstance(expression, ast.Attribute):

            return expression.attr == "MODE_ECB"

        if isinstance(expression, ast.Constant):

            # PyCryptodome defines MODE_ECB as integer 1.

            return (
                type(expression.value) is int
                and expression.value == 1
            )

        return False

class CryptographyAnalyzer:

    def __init__(self):

        self.tracker = AssignmentTracker()

        self.context_analyzer = (
            SecurityContextAnalyzer()
        )

        self.hash_analyzer = HashAlgorithmAnalyzer()

        self.mode_analyzer = EncryptionModeAnalyzer()

    def analyze(
        self,
        tree: ast.Module
    ) -> list[CryptoIssue]:

        if not isinstance(tree, ast.Module):

            raise TypeError(
                "Expected a Python module AST"
            )

        parents = self.context_analyzer.build_parent_map(
            tree
        )

        tracked_calls = {
            id(call.node): call.bindings

            for call in self.tracker.discover(tree)
        }

        issues = []

        for resolved in FunctionCallDiscovery().discover(
            tree
        ):

            if resolved.resolution != CallResolution.IMPORT:

                continue

            call = resolved.node

            function_name = resolved.qualified_name

            bindings = tracked_calls.get(
                id(call),
                {}
            )

            hash_issue = self.hash_analyzer.analyze(
                function_name,
                call,
                bindings
            )

            if hash_issue is not None:

                algorithm = (
                    "MD5"

                    if hash_issue == CryptoIssueType.WEAK_MD5

                    else "SHA-1"
                )

                issues.append(
                    CryptoIssue(
                        node=call,
                        issue_type=hash_issue,
                        function_name=function_name,
                        algorithm=algorithm
                    )
                )

            if function_name in INSECURE_RANDOM_FUNCTIONS:

                if self.context_analyzer.is_security_sensitive(
                    call,
                    parents
                ):

                    issues.append(
                        CryptoIssue(
                            node=call,
                            issue_type=(
                                CryptoIssueType.INSECURE_RANDOM
                            ),
                            function_name=function_name,
                            algorithm="Non-cryptographic PRNG"
                        )
                    )

            if function_name in WEAK_CIPHER_FUNCTIONS:

                issues.append(
                    CryptoIssue(
                        node=call,
                        issue_type=CryptoIssueType.WEAK_CIPHER,
                        function_name=function_name,
                        algorithm=function_name
                    )
                )

            if self.mode_analyzer.analyze(
                function_name,
                call,
                bindings
            ):

                issues.append(
                    CryptoIssue(
                        node=call,
                        issue_type=CryptoIssueType.ECB_MODE,
                        function_name=function_name,
                        algorithm="ECB"
                    )
                )

        return sorted(
            issues,
            key=lambda issue: (
                issue.node.lineno,
                issue.node.col_offset,
                issue.issue_type.value
            )
        )