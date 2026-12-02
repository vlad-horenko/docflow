"""Точка входу ASGI-застосунку DocFlow API."""

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, OperationalError

from . import cache
from .api import router
from .config import get_settings
from .db import dispose_engine, get_engine
from .logging_config import setup_logging
from .metrics import APP_INFO, DEPENDENCY_UP, MetricsMiddleware

log = logging.getLogger("docflow.api")


def _db_ok() -> bool:
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001 — будь-яка помилка означає «не готовий»
        return False


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    setup_logging(settings.log_level)
    APP_INFO.labels(settings.app_version, settings.app_env).set(1)
    log.info("запуск DocFlow API %s (%s)", settings.app_version, settings.app_env)
    yield
    # Фактор IX: після SIGTERM uvicorn завершує активні запити, далі звільняються ресурси.
    log.info("отримано сигнал завершення, закриття з'єднань")
    dispose_engine()
    cache.set_redis(None)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="DocFlow API",
        version=settings.app_version,
        description="Сервіс електронного документообігу для малих підприємств",
        lifespan=lifespan,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )
    app.add_middleware(MetricsMiddleware)

    @app.middleware("http")
    async def access_log(request: Request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        if request.url.path not in ("/metrics", "/healthz", "/readyz"):
            log.info(
                "request",
                extra={
                    "extra_fields": {
                        "method": request.method,
                        "path": request.url.path,
                        "status": response.status_code,
                        "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                    }
                },
            )
        return response

    @app.exception_handler(OperationalError)
    @app.exception_handler(DBAPIError)
    async def db_unavailable(_: Request, exc: Exception) -> JSONResponse:
        log.error("помилка БД: %s", getattr(exc, "orig", exc))
        return JSONResponse(status_code=503, content={"detail": "База даних тимчасово недоступна"})

    @app.get("/healthz", tags=["ops"])
    def healthz() -> dict:
        """Liveness: процес живий (залежності не перевіряються)."""
        return {"status": "ok", "version": settings.app_version}

    @app.get("/readyz", tags=["ops"])
    def readyz() -> JSONResponse:
        """Readiness: чи готовий сервіс обслуговувати запити (БД обов'язкова, кеш — ні)."""
        db_ok = _db_ok()
        redis_ok = cache.ping()
        DEPENDENCY_UP.labels("postgres").set(int(db_ok))
        DEPENDENCY_UP.labels("redis").set(int(redis_ok))
        body = {
            "status": "ready" if db_ok else "not_ready",
            "checks": {"postgres": "ok" if db_ok else "fail", "redis": "ok" if redis_ok else "fail"},
            "version": settings.app_version,
        }
        return JSONResponse(status_code=200 if db_ok else 503, content=body)

    @app.get("/metrics", include_in_schema=False)
    def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    app.include_router(router)
    return app


app = create_app()
