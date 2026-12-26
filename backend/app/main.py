from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.routes import admin, auth, interview, investors, legacy, meetings, pitches
from app.core.config import settings
from app.core.logging import setup_logging
from app.db.session import engine
from app.services.ai.client import AIQuotaError, AIUnavailableError

setup_logging()
log = logging.getLogger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.is_production and len(settings.SECRET_KEY) < 32:
        raise RuntimeError("SECRET_KEY must be set (32+ chars) in production")
    if "SECRET_KEY" not in settings.model_fields_set:
        log.warning("SECRET_KEY not set: using a random key — all sessions reset on restart. Set SECRET_KEY in backend/.env.")
    if settings.EMBEDDED_WORKER:
        from app.worker.runner import start_background, stop_background

        start_background()
        log.info("embedded worker + scheduler started")
    yield
    if settings.EMBEDDED_WORKER:
        stop_background()


app = FastAPI(title=f"{settings.APP_NAME} API", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


@app.exception_handler(AIQuotaError)
async def quota_handler(_: Request, exc: AIQuotaError):
    return JSONResponse(status_code=503, content={"detail": str(exc)}, headers={"Retry-After": "30"})


@app.exception_handler(AIUnavailableError)
async def ai_unavailable_handler(_: Request, exc: AIUnavailableError):
    return JSONResponse(status_code=503, content={"detail": "The AI service is temporarily unavailable. Please try again shortly."})


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    errors = exc.errors()
    first = errors[0] if errors else {}
    field = ".".join(str(x) for x in first.get("loc", [])[1:])
    msg = f"{field}: {first.get('msg')}" if field else first.get("msg", "Invalid request")
    return JSONResponse(status_code=422, content={"detail": msg, "errors": [{"loc": e.get("loc"), "msg": e.get("msg")} for e in errors]})


@app.exception_handler(Exception)
async def unhandled(_: Request, exc: Exception):
    log.exception("unhandled error: %s", exc)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.get("/")
def root():
    return {"message": f"{settings.APP_NAME} API is running", "docs": "/docs"}


@app.get("/health")
def health():
    db_ok = True
    try:
        with engine.connect() as c:
            c.execute(text("select 1"))
    except Exception:  # noqa: BLE001
        db_ok = False
    return JSONResponse(status_code=200 if db_ok else 503, content={"status": "ok" if db_ok else "degraded", "database": db_ok})


for r in (auth.router, pitches.router, interview.router, investors.router, meetings.router, admin.router, legacy.router):
    app.include_router(r)
