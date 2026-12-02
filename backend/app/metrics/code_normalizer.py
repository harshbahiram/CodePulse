import ast
import hashlib

from app.core.quality_policy import (
    MAX_NORMALIZED_STATEMENT_BYTES
)


class NormalizationLimitError(ValueError):

    pass


class CodeNormalizer:

    def normalize(self, node: ast.AST) -> str:

        if not isinstance(node, ast.AST):

            raise TypeError(
                "Expected an AST node"
            )

        normalized = ast.dump(
            node,
            annotate_fields=True,
            include_attributes=False
        )

        if (
            len(normalized.encode("utf-8"))
            > MAX_NORMALIZED_STATEMENT_BYTES
        ):

            raise NormalizationLimitError(
                "Normalized statement exceeds limit"
            )

        return normalized

    def fingerprint(self, node: ast.AST) -> str:

        normalized = self.normalize(node)

        return hashlib.sha256(
            normalized.encode("utf-8")
        ).hexdigest()

    def fingerprint_block(
        self,
        fingerprints: list[str]
    ) -> str:

        payload = "|".join(fingerprints)

        return hashlib.sha256(
            payload.encode("ascii")
        ).hexdigest()