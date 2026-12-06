from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.request_limits import RequestLimits
from app.core.telemetry import ObserveRequests
from app.api.routes.health import router as health_router
from app.api.routes.advice import router as advice_router
from app.api.routes.auth import router as auth_router
from app.api.routes.scans import router as scan_router
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import JSONResponse
from app.api.routes.repositories import router as repository_router
from app.api.exception_handlers import (
    register_exception_handlers
)


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="AI-Powered GitHub Repository Auditor",
    debug=settings.DEBUG
)

register_exception_handlers(app)


# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "Idempotency-Key", "X-Request-ID"]
)
app.add_middleware(RequestLimits, prefix=settings.API_V1_PREFIX,
                   production=settings.APP_ENV.lower() not in {"development","test"})
app.add_middleware(ObserveRequests)


app.include_router(
    health_router,
    prefix=settings.API_V1_PREFIX
)

app.include_router(
    repository_router,
    prefix=settings.API_V1_PREFIX
)

app.include_router(advice_router, prefix=settings.API_V1_PREFIX)
app.include_router(auth_router, prefix=settings.API_V1_PREFIX)
app.include_router(scan_router, prefix=settings.API_V1_PREFIX)


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    if request.url.path.startswith(f"{settings.API_V1_PREFIX}/auth/"):
        return JSONResponse({"detail": "Invalid account details"}, status_code=422)
    return await request_validation_exception_handler(request, exc)


@app.get("/")
def root():
    return {
        "message": "Welcome to CodePulse API",
        "version": settings.APP_VERSION,
        "documentation": "/docs"
    }
