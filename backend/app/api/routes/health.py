import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from redis import Redis, RedisError
from redis.backoff import NoBackoff
from redis.retry import Retry
from fastapi.responses import JSONResponse
from app.core.telemetry import metrics

from app.core.config import settings
from app.database.connection import get_db


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/health",
    tags=["Health"]
)


@router.get("")
def health_check():
    return {
        "status": "healthy",
        "application": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV
    }


@router.get("/db")
def database_health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "PostgreSQL",
            "connection": "successful"
        }

    except SQLAlchemyError:
        logger.warning("Database health check failed")

        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        )


def redis_status():
    if not settings.REDIS_URL:
        return "disabled"
    try:
        with Redis.from_url(settings.REDIS_URL.get_secret_value(), socket_connect_timeout=1,
                            socket_timeout=1, retry=Retry(NoBackoff(), 0)) as connection:
            return "healthy" if connection.ping() else "unavailable"
    except (RedisError, ValueError, OSError):
        return "unavailable"


@router.get("/redis")
def redis_health():
    status = redis_status()
    return JSONResponse({"status":status}, status_code=503 if status=="unavailable" else 200)


@router.get("/ready")
def ready(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        database = "healthy"
    except SQLAlchemyError:
        database = "unavailable"
    redis = redis_status()
    ok = database == "healthy" and redis != "unavailable"
    return JSONResponse({"status":"ready" if ok else "unavailable","database":database,"redis":redis},
                        status_code=200 if ok else 503)


@router.get("/metrics")
def operational_metrics():
    return metrics()
