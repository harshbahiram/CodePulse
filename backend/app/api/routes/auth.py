from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.connection import get_db
from app.models.audit import LoginSession, User
from app.schemas.scan import Category, CATEGORIES
from app.services.authentication import (
    ACCESS_TTL, DUMMY_HASH, HASHER, REFRESH_TTL, bearer, current_user, digest, rotate, sign_in, unauthorized,
)


router = APIRouter(prefix="/auth", tags=["Authentication"])
COOKIE = "codepulse_refresh"


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password: SecretStr = Field(min_length=12, max_length=256)

    @field_validator("email", mode="before")
    @classmethod
    def normalize(cls, value):
        return value.strip().casefold() if isinstance(value, str) else value


class Profile(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    preferences: dict


class TokenPairResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = int(ACCESS_TTL.total_seconds())


def issue(response, pair):
    access, refresh = pair
    response.set_cookie(COOKIE, refresh, httponly=True, samesite="strict",
                        secure=settings.APP_ENV.lower() not in {"development", "test"},
                        path=f"{settings.API_V1_PREFIX}/auth", max_age=int(REFRESH_TTL.total_seconds()))
    response.headers["Cache-Control"] = "no-store"
    return TokenPairResponse(access_token=access)


@router.post("/register", response_model=Profile, status_code=201)
def register(credentials: Credentials, db: Session = Depends(get_db)):
    user = User(email=credentials.email, password_hash=HASHER.hash(credentials.password.get_secret_value()))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Account cannot be registered") from None
    return user


@router.post("/login", response_model=TokenPairResponse)
def login(credentials: Credentials, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == credentials.email))
    verified = HASHER.verify(credentials.password.get_secret_value(), user.password_hash if user else DUMMY_HASH)
    if not verified or user is None:
        raise unauthorized()
    return issue(response, sign_in(db, user))


@router.post("/refresh", response_model=TokenPairResponse)
def refresh(request: Request, response: Response, db: Session = Depends(get_db)):
    return issue(response, rotate(db, request.cookies.get(COOKIE)))


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Session = Depends(get_db), auth=Depends(bearer)):
    cookie = request.cookies.get(COOKIE)
    if cookie and len(cookie) <= 128:
        db.execute(update(LoginSession).where(LoginSession.refresh_digest == digest(cookie)).values(revoked=True))
    if auth and len(auth.credentials) <= 128:
        db.execute(update(LoginSession).where(LoginSession.access_digest == digest(auth.credentials)).values(revoked=True))
    db.commit()
    response.delete_cookie(COOKIE, path=f"{settings.API_V1_PREFIX}/auth")
    response.headers["Cache-Control"] = "no-store"


@router.get("/me", response_model=Profile)
def me(user: User = Depends(current_user)):
    return user


class Preferences(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    display_name: str = Field(default="", max_length=80)
    categories: list[Category] = Field(min_length=1, max_length=len(CATEGORIES))
    include_ai: bool = False
    theme: Literal["light", "dark"] = "light"

    @field_validator("categories")
    @classmethod
    def unique_categories(cls, value):
        if len(set(value)) != len(value):
            raise ValueError("Select distinct categories")
        return [key for key in CATEGORIES if key in value]


@router.put("/preferences", response_model=Profile)
def preferences(request: Preferences, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.preferences = request.model_dump()
    db.commit()
    return user


@router.post("/sessions/revoke-others", status_code=204)
def revoke_others(user: User = Depends(current_user), db: Session = Depends(get_db), auth=Depends(bearer)):
    db.execute(update(LoginSession).where(LoginSession.user_id == user.id,
               LoginSession.access_digest != digest(auth.credentials), LoginSession.revoked.is_(False)).values(revoked=True))
    db.commit()
