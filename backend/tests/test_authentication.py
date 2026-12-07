from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.auth import COOKIE
from app.database.connection import get_db
from app.main import app
from app.models.audit import LoginSession, User, utcnow
from test_audit_storage import store


@pytest.fixture
def client(store):
    def connect():
        with Session(store) as db:
            yield db
    app.dependency_overrides[get_db] = connect
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db)


def account(client, email="one@example.test"):
    credentials = {"email": email, "password": "test-fixture-password"}
    assert client.post("/api/v1/auth/register", json=credentials).status_code == 201
    response = client.post("/api/v1/auth/login", json=credentials)
    assert response.status_code == 200
    assert "HttpOnly" in response.headers["set-cookie"]
    assert response.headers["cache-control"] == "no-store"
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def test_rotation_replay_logout_and_storage(client, store):
    headers = account(client)
    path = "/api/v1/auth"
    cookie = client.cookies.get(COOKIE)
    assert client.get(path + "/me", headers=headers).json()["email"] == "one@example.test"
    with Session(store) as db:
        assert db.scalar(select(User)).password_hash.startswith("$argon2id$")
        row = db.scalar(select(LoginSession))
        assert row.refresh_digest != cookie and row.access_digest not in headers["Authorization"]
    rotated = client.post(path + "/refresh")
    assert rotated.status_code == 200
    assert client.post(path + "/refresh", headers={"Cookie": f"{COOKIE}={cookie}"}).status_code == 401
    assert client.get(path + "/me", headers=headers).status_code == 401
    headers = {"Authorization": "Bearer " + rotated.json()["access_token"]}
    assert client.get(path + "/me", headers=headers).status_code == 200
    assert client.post(path + "/logout").status_code == 204
    assert client.get(path + "/me", headers=headers).status_code == 401
    assert client.post(path + "/refresh").status_code == 401


def test_invalid_credentials_and_validation_redaction(client):
    account(client)
    data = {"email": "ONE@example.test", "password": "test-fixture-password"}
    assert client.post("/api/v1/auth/register", json=data).status_code == 409
    assert client.post("/api/v1/auth/login", json=data | {"password": "another-test-password"}).status_code == 401
    bad = client.post("/api/v1/auth/login", json=data | {"password": "private"})
    assert bad.status_code == 422 and "private" not in bad.text


def test_expired_session(client, store):
    headers = account(client)
    with Session(store) as db:
        session = db.scalar(select(LoginSession))
        session.refresh_expires = utcnow() - timedelta(seconds=1)
        db.commit()
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    assert client.post("/api/v1/auth/refresh").status_code == 401


def test_profile_preferences_and_revocation_are_owner_scoped(client):
    first = account(client)
    token = client.post("/api/v1/auth/login", json={"email":"one@example.test","password":"test-fixture-password"}).json()
    second = {"Authorization": "Bearer " + token["access_token"]}
    other = account(client, "other@example.test")
    payload = {"display_name":"Engineering","categories":["security"],"include_ai":True,"theme":"dark"}
    assert client.put("/api/v1/auth/preferences", headers=first, json=payload).json()["preferences"] == payload
    assert client.put("/api/v1/auth/preferences", headers=first, json=payload | {"categories":[]}).status_code == 422
    assert client.get("/api/v1/auth/me", headers=other).json()["preferences"] == {}
    assert client.post("/api/v1/auth/sessions/revoke-others", headers=first).status_code == 204
    assert client.get("/api/v1/auth/me", headers=second).status_code == 401
    assert client.get("/api/v1/auth/me", headers=first).status_code == 200
    assert client.get("/api/v1/auth/me", headers=other).status_code == 200
