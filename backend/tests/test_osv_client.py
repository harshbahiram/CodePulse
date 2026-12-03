import json

import httpx
import pytest

from app.integrations.osv.client import (
    OSVClient,
    OSVPackage
)

from app.integrations.osv.exceptions import (
    OSVRateLimitError,
    OSVResponseError,
    OSVTimeoutError,
    OSVConnectionError
)


def make_package():

    return OSVPackage(
        name="requests",
        ecosystem="PyPI",
        version="2.19.0"
    )


def test_package_query():

    assert make_package().to_query() == {
        "package": {
            "name": "requests",
            "ecosystem": "PyPI"
        },
        "version": "2.19.0"
    }


def test_batch_query():

    def handler(request):

        assert request.method == "POST"

        assert request.url.path == "/v1/querybatch"

        payload = json.loads(request.content)

        assert payload["queries"][0] == (
            make_package().to_query()
        )

        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "vulns": [
                            {"id": "TEST-2026-001"}
                        ]
                    }
                ]
            }
        )

    transport = httpx.MockTransport(handler)

    with OSVClient(
        transport=transport
    ) as client:

        result = client.query_batch([
            make_package()
        ])

    assert result[make_package()] == [
        "TEST-2026-001"
    ]


def test_no_vulnerabilities():

    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json={"results": [{}]}
        )
    )

    with OSVClient(
        transport=transport
    ) as client:

        result = client.query_batch([
            make_package()
        ])

    assert result[make_package()] == []


def test_advisory_retrieval():

    def handler(request):

        assert request.url.path == (
            "/v1/vulns/TEST-2026-001"
        )

        return httpx.Response(
            200,
            json={
                "id": "TEST-2026-001"
            }
        )

    with OSVClient(
        transport=httpx.MockTransport(handler)
    ) as client:

        result = client.get_vulnerability(
            "TEST-2026-001"
        )

    assert result["id"] == "TEST-2026-001"


def test_pagination():

    def handler(request):

        query = json.loads(
            request.content
        )["queries"][0]

        if "page_token" not in query:

            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "vulns": [
                                {"id": "TEST-001"}
                            ],

                            "next_page_token": "next"
                        }
                    ]
                }
            )

        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "vulns": [
                            {"id": "TEST-002"}
                        ]
                    }
                ]
            }
        )

    with OSVClient(
        transport=httpx.MockTransport(handler)
    ) as client:

        result = client.query_batch([
            make_package()
        ])

    assert result[make_package()] == [
        "TEST-001",
        "TEST-002"
    ]


def test_rate_limit():

    transport = httpx.MockTransport(
        lambda request: httpx.Response(429)
    )

    with OSVClient(
        transport=transport
    ) as client:

        with pytest.raises(OSVRateLimitError):

            client.query_batch([make_package()])


def test_invalid_response():

    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json={"results": []}
        )
    )

    with OSVClient(
        transport=transport
    ) as client:

        with pytest.raises(OSVResponseError):

            client.query_batch([make_package()])


def test_timeout():

    def handler(request):

        raise httpx.ReadTimeout(
            "Synthetic timeout"
        )

    with OSVClient(
        transport=httpx.MockTransport(handler)
    ) as client:

        with pytest.raises(OSVTimeoutError):

            client.query_batch([make_package()])


def test_connection_error():

    def handler(request):

        raise httpx.ConnectError(
            "Synthetic connection failure"
        )

    with OSVClient(
        transport=httpx.MockTransport(handler)
    ) as client:

        with pytest.raises(OSVConnectionError):

            client.query_batch([make_package()])


def test_invalid_ecosystem():

    package = OSVPackage(
        name="requests",
        ecosystem="unknown",
        version="2.19.0"
    )

    with pytest.raises(ValueError):

        OSVClient.validate_package(package)


def test_invalid_advisory_identifier():

    with OSVClient() as client:

        with pytest.raises(ValueError):

            client.get_vulnerability(
                "../../invalid"
            )


def test_empty_batch():

    with OSVClient() as client:

        assert client.query_batch([]) == {}