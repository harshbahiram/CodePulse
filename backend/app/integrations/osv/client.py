import json
import re

from dataclasses import dataclass
from time import monotonic

import httpx
from app.core.config import settings

from app.core.security_policy import (
    OSV_API_BASE_URL,
    OSV_TIMEOUT_SECONDS,
    OSV_SUPPORTED_ECOSYSTEMS,
    MAX_OSV_BATCH_SIZE,
    MAX_OSV_PACKAGES,
    MAX_OSV_RESPONSE_BYTES,
    MAX_OSV_PAGES_PER_BATCH,
    MAX_OSV_SCAN_SECONDS,
    MAX_OSV_PACKAGE_NAME_LENGTH,
    MAX_OSV_VERSION_LENGTH
)

from app.integrations.osv.exceptions import (
    OSVConnectionError,
    OSVTimeoutError,
    OSVResponseError,
    OSVRateLimitError,
    OSVLimitError
)


@dataclass(frozen=True, slots=True)
class OSVPackage:

    name: str

    ecosystem: str

    version: str

    def to_query(self):

        return {
            "package": {
                "name": self.name,
                "ecosystem": self.ecosystem
            },
            "version": self.version
        }


class OSVClient:

    def __init__(
        self,
        transport: httpx.BaseTransport | None = None
    ):

        self.client = httpx.Client(
            base_url=OSV_API_BASE_URL,
            timeout=OSV_TIMEOUT_SECONDS,
            follow_redirects=False,
            trust_env=False,
            proxy=settings.OUTBOUND_PROXY if transport is None else None,
            transport=transport,
            headers={
                "Accept": "application/json",
                "User-Agent": "CodePulse"
            }
        )

        self.deadline = (
            monotonic() + MAX_OSV_SCAN_SECONDS
        )

    def __enter__(self):

        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback
    ):

        self.close()

    def close(self):

        self.client.close()

    @staticmethod
    def validate_package(package):

        if package.ecosystem not in (
            OSV_SUPPORTED_ECOSYSTEMS
        ):

            raise ValueError(
                "Unsupported package ecosystem"
            )

        if not (
            1 <= len(package.name)
            <= MAX_OSV_PACKAGE_NAME_LENGTH
        ):

            raise ValueError(
                "Invalid package name"
            )

        if not (
            1 <= len(package.version)
            <= MAX_OSV_VERSION_LENGTH
        ):

            raise ValueError(
                "Invalid package version"
            )

        if not re.fullmatch(
            r"[A-Za-z0-9@._:/-]+",
            package.name
        ):

            raise ValueError(
                "Invalid package name format"
            )

        if not re.fullmatch(
            r"[A-Za-z0-9.!+_-]+",
            package.version
        ):

            raise ValueError(
                "Invalid package version format"
            )

    def _request(
        self,
        method,
        endpoint,
        payload=None
    ):

        remaining = self.deadline - monotonic()

        if remaining <= 0:

            raise OSVLimitError(
                "OSV scan deadline reached"
            )

        try:

            with self.client.stream(
                method,
                endpoint,
                json=payload,
                timeout=min(
                    OSV_TIMEOUT_SECONDS,
                    remaining
                )
            ) as response:

                if response.status_code == 429:

                    raise OSVRateLimitError(
                        "OSV rate limit reached"
                    )

                if response.status_code != 200:

                    raise OSVResponseError(
                        "OSV request failed"
                    )

                content = bytearray()

                for chunk in response.iter_bytes():

                    if monotonic() >= self.deadline:

                        raise OSVLimitError(
                            "OSV scan deadline reached"
                        )

                    if (
                        len(content) + len(chunk)
                        > MAX_OSV_RESPONSE_BYTES
                    ):

                        raise OSVLimitError(
                            "OSV response limit exceeded"
                        )

                    content.extend(chunk)

        except httpx.TimeoutException:

            raise OSVTimeoutError(
                "OSV request timed out"
            ) from None

        except httpx.RequestError:

            raise OSVConnectionError(
                "Unable to connect to OSV"
            ) from None

        try:

            result = json.loads(content)

        except (
            ValueError,
            UnicodeError,
            RecursionError
        ):

            raise OSVResponseError(
                "OSV returned invalid JSON"
            ) from None

        if not isinstance(result, dict):

            raise OSVResponseError(
                "Invalid OSV response structure"
            )

        return result

    def query_batch(
        self,
        packages: list[OSVPackage]
    ):

        if len(packages) > MAX_OSV_PACKAGES:

            raise OSVLimitError(
                "OSV package limit exceeded"
            )

        for package in packages:

            self.validate_package(package)

        all_results = {
            package: set()
            for package in packages
        }

        for start in range(
            0,
            len(packages),
            MAX_OSV_BATCH_SIZE
        ):

            batch = packages[
                start:start + MAX_OSV_BATCH_SIZE
            ]

            pending = [
                (package, package.to_query())
                for package in batch
            ]

            for _ in range(
                MAX_OSV_PAGES_PER_BATCH
            ):

                if not pending:

                    break

                response = self._request(
                    "POST",
                    "querybatch",
                    {
                        "queries": [
                            query
                            for _, query in pending
                        ]
                    }
                )

                results = response.get("results")

                if (
                    not isinstance(results, list)
                    or len(results) != len(pending)
                ):

                    raise OSVResponseError(
                        "Invalid OSV batch results"
                    )

                next_pending = []

                for (
                    package,
                    query
                ), result in zip(pending, results):

                    if not isinstance(result, dict):

                        raise OSVResponseError(
                            "Invalid OSV package result"
                        )

                    vulnerabilities = result.get(
                        "vulns",
                        []
                    )

                    if not isinstance(
                        vulnerabilities,
                        list
                    ):

                        raise OSVResponseError(
                            "Invalid vulnerability list"
                        )

                    for vulnerability in vulnerabilities:

                        if not isinstance(
                            vulnerability,
                            dict
                        ):

                            raise OSVResponseError(
                                "Invalid vulnerability entry"
                            )

                        identifier = vulnerability.get(
                            "id"
                        )

                        if not self.valid_identifier(
                            identifier
                        ):

                            raise OSVResponseError(
                                "Invalid vulnerability identifier"
                            )

                        all_results[package].add(
                            identifier
                        )

                    token = result.get(
                        "next_page_token"
                    )

                    if token:

                        if (
                            not isinstance(token, str)
                            or len(token) > 8192
                            or token == query.get(
                                "page_token"
                            )
                        ):

                            raise OSVResponseError(
                                "Invalid pagination token"
                            )

                        next_query = package.to_query()

                        next_query["page_token"] = token

                        next_pending.append(
                            (package, next_query)
                        )

                pending = next_pending

            if pending:

                raise OSVLimitError(
                    "OSV pagination limit reached"
                )

        return {
            package: sorted(identifiers)

            for package, identifiers
            in all_results.items()
        }

    @staticmethod
    def valid_identifier(identifier):

        return (
            isinstance(identifier, str)
            and len(identifier) <= 200
            and re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9._-]*",
                identifier
            ) is not None
        )

    def get_vulnerability(self, identifier):

        if not self.valid_identifier(identifier):

            raise ValueError(
                "Invalid vulnerability identifier"
            )

        result = self._request(
            "GET",
            f"vulns/{identifier}"
        )

        if result.get("id") != identifier:

            raise OSVResponseError(
                "Unexpected vulnerability identifier"
            )

        return result
