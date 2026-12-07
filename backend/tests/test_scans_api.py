import pytest

from test_audit_storage import store
from test_authentication import client, account


URL = "/api/v1/scans"
BODY = {"repository_url": "https://github.com/Example/Repo"}


def test_submit_history_and_cancel(client):
    owner = account(client)
    assert client.post(URL, json=BODY).status_code == 401
    headers = owner | {"Idempotency-Key": "fixture"}
    first = client.post(URL, json=BODY, headers=headers)
    assert first.status_code == 202
    scan = first.json()
    assert scan["status"] == "queued" and scan["repository"] == "example/repo"
    assert client.post(URL, json=BODY, headers=headers).json()["id"] == scan["id"]
    assert client.post(URL, json=BODY | {"branch": "other"}, headers=headers).status_code == 409
    history = client.get(URL, params={"status": "queued", "limit": 1}, headers=owner).json()
    assert history["total"] == 1 and history["items"][0]["id"] == scan["id"]
    base = f"{URL}/{scan['id']}"
    assert client.get(base + "/report", headers=owner).status_code == 409
    assert client.post(base + "/cancel", headers=owner).json()["status"] == "cancelled"
    assert client.get(base + "/status", headers=owner).json()["progress"] == 0


def test_other_user_cannot_access_artifacts(client):
    owner = account(client)
    scan_id = client.post(URL, json=BODY, headers=owner).json()["id"]
    other = account(client, "other@example.test")
    assert client.get(URL, headers=other).json()["total"] == 0
    for suffix in ["", "/status", "/report", "/findings", "/recommendations"]:
        assert client.get(f"{URL}/{scan_id}{suffix}", headers=other).status_code == 404
    assert client.post(f"{URL}/{scan_id}/cancel", headers=other).status_code == 404


def test_scan_validation(client):
    headers = account(client)
    for body in [BODY | {"options": {"max_files": 9999}}, BODY | {"options": {"categories": []}},
                 {"repository_url": "http://localhost/db"}]:
        assert client.post(URL, headers=headers, json=body).status_code == 422
    assert client.get(URL, headers=headers, params={"limit": 100000}).status_code == 422


def test_active_job_limit_preserves_idempotent_retries(client):
    owner = account(client)
    for n in range(10):
        assert client.post(URL, json=BODY, headers=owner | {"Idempotency-Key":str(n)}).status_code == 202
    assert client.post(URL, json=BODY, headers=owner).status_code == 429
    assert client.post(URL, json=BODY, headers=owner | {"Idempotency-Key":"0"}).status_code == 202
