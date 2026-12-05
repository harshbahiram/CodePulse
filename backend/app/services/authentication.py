import hashlib
import secrets
from datetime import timedelta

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.audit import LoginSession, Repository, Scan, User, utcnow


HASHER = PasswordHash.recommended()
DUMMY_HASH = HASHER.hash(secrets.token_urlsafe(32))
ACCESS_TTL = timedelta(minutes=15)
REFRESH_TTL = timedelta(days=14)
bearer = HTTPBearer(auto_error=False)


def digest(value: str):
    return hashlib.sha256(value.encode()).hexdigest()


def unauthorized():
    return HTTPException(401, "Authentication required", headers={"WWW-Authenticate": "Bearer"})


def new_tokens():
    return secrets.token_urlsafe(32), secrets.token_urlsafe(48)


def sign_in(db, user):
    access, refresh = new_tokens()
    now = utcnow()
    db.add(LoginSession(user_id=user.id, access_digest=digest(access), refresh_digest=digest(refresh),
                        access_expires=now + ACCESS_TTL, refresh_expires=now + REFRESH_TTL))
    db.commit()
    return access, refresh


def rotate(db, cookie):
    if not cookie or len(cookie) > 128:
        raise unauthorized()
    access, refresh = new_tokens()
    now = utcnow()
    changed = db.execute(update(LoginSession).where(
        LoginSession.refresh_digest == digest(cookie), LoginSession.refresh_expires > now,
        LoginSession.revoked.is_(False)).values(access_digest=digest(access),
        refresh_digest=digest(refresh), access_expires=now + ACCESS_TTL))
    if not changed.rowcount:
        db.rollback()
        raise unauthorized()
    db.commit()
    return access, refresh


def current_user(db: Session = Depends(get_db),
                 auth: HTTPAuthorizationCredentials | None = Depends(bearer)) -> User:
    if auth is None or len(auth.credentials) > 128:
        raise unauthorized()
    user = db.scalar(select(User).join(LoginSession).where(
        LoginSession.access_digest == digest(auth.credentials), LoginSession.revoked.is_(False),
        LoginSession.access_expires > utcnow(), LoginSession.refresh_expires > utcnow()))
    if user is None:
        raise unauthorized()
    return user


def owned_scan(db, user_id, scan_id):
    scan = db.scalar(select(Scan).join(Repository, Scan.repository_id == Repository.id)
                     .where(Scan.id == scan_id, Repository.owner_id == user_id))
    if scan is None:
        raise HTTPException(404, "Scan not found")
    return scan
