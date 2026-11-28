import base64
import binascii
import hashlib

from app.core.file_policy import MAX_FILE_SIZE

from app.integrations.github.client import GitHubClient

from app.schemas.repository import RepositorySnapshot

from app.schemas.repository_tree import RepositoryTreeEntry

from app.schemas.repository_file import RepositoryFileContent

from app.services.file_filter_service import FileFilterService

from app.services.exceptions import (
    InvalidFileContentError,
    UnsupportedFileEncodingError,
    FileNotAllowedError
)


class FileContentService:

    def __init__(self, github_client: GitHubClient):

        self.github_client = github_client

        self.file_filter = FileFilterService()

    def _decode_base64(
        self,
        content: str
    ) -> bytes:

        if not isinstance(content, str):
            raise InvalidFileContentError(
                "Invalid encoded file content"
            )

        compact_content = (
            content.replace("\n", "").replace("\r", "")
        )

        max_encoded_size = (
            4 * ((MAX_FILE_SIZE + 2) // 3)
        )

        if len(compact_content) > max_encoded_size:
            raise InvalidFileContentError(
                "Encoded file exceeds size limit"
            )

        try:
            return base64.b64decode(
                compact_content,
                validate=True
            )

        except (binascii.Error, ValueError) as exc:

            raise InvalidFileContentError(
                "Invalid Base64 file content"
            ) from exc

    def _verify_blob_sha(
        self,
        content: bytes,
        expected_sha: str
    ) -> None:

        header = (
            f"blob {len(content)}\0"
        ).encode("ascii")

        actual_sha = hashlib.sha1(
            header + content,
            usedforsecurity=False
        ).hexdigest()

        if actual_sha != expected_sha.lower():

            raise InvalidFileContentError(
                "Retrieved blob SHA does not match"
            )

    def _decode_text(
        self,
        content: bytes
    ) -> str:

        if b"\x00" in content:
            raise UnsupportedFileEncodingError(
                "Binary file content is not supported"
            )

        try:
            text = content.decode("utf-8-sig")

        except UnicodeDecodeError as exc:

            raise UnsupportedFileEncodingError(
                "File is not valid UTF-8 text"
            ) from exc

        if any(
            ord(char) < 32
            and char not in "\n\r\t\f"
            for char in text
        ):
            raise UnsupportedFileEncodingError(
                "File contains unsupported control characters"
            )

        return text

    def get_file_content(
        self,
        snapshot: RepositorySnapshot,
        entry: RepositoryTreeEntry
    ) -> RepositoryFileContent:

        if snapshot.repository.private:
            raise FileNotAllowedError(
                "Private repositories are not supported"
            )

        skip_reason = self.file_filter.get_skip_reason(
            entry
        )

        if skip_reason is not None:

            raise FileNotAllowedError(
                f"File rejected: {skip_reason.value}"
            )

        repository = snapshot.repository

        endpoint = (
            f"/repos/{repository.owner.login}/"
            f"{repository.name}/git/blobs/{entry.sha}"
        )

        data = self.github_client.get(endpoint)

        if not isinstance(data, dict):
            raise InvalidFileContentError(
                "Invalid GitHub blob response"
            )

        if data.get("sha") != entry.sha:
            raise InvalidFileContentError(
                "GitHub blob SHA mismatch"
            )

        if data.get("encoding") != "base64":
            raise UnsupportedFileEncodingError(
                "Unsupported GitHub blob encoding"
            )

        size = data.get("size")

        if (
            type(size) is not int
            or size < 0
            or size > MAX_FILE_SIZE
            or size != entry.size
        ):
            raise InvalidFileContentError(
                "Invalid GitHub blob size"
            )

        raw_content = self._decode_base64(
            data.get("content")
        )

        if len(raw_content) != size:

            raise InvalidFileContentError(
                "Decoded file size does not match"
            )

        self._verify_blob_sha(
            raw_content,
            entry.sha
        )

        text = self._decode_text(raw_content)

        return RepositoryFileContent(
            path=entry.path,
            sha=entry.sha,
            commit_sha=snapshot.commit.sha,
            size=len(raw_content),
            encoding="utf-8",
            content=text
        )