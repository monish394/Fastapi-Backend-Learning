import asyncio
import logging
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.config import request_id_ctx, settings, setup_logging
from app.database.connection import AsyncSessionLocal, engine
from app.database.redis_client import close_redis, init_redis, redis_client
from app.handlers.exception_handlers import register_exception_handlers
from app.routes import auth_routes, film_routes, review_routes, storage_routes, ui_routes
from app.services.event_publisher import event_publisher


# Initialize structured JSON logging
setup_logging()
logger = logging.getLogger("app.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("==> [STARTUP] Film Review Platform API Day4 starting up")
    logger.info(f"==> [STARTUP] Loaded configuration: api_version={settings.api_version}")
    logger.info("==> [STARTUP] Schema managed via Alembic migrations")

    try:
        await init_redis()
    except Exception as e:
        logger.warning("==> [STARTUP] Redis connection check deferred or failed: %s", str(e))

    try:
        await asyncio.to_thread(event_publisher.init_queue)
    except Exception as e:
        logger.warning("==> [STARTUP] SQS event publisher initialization deferred or failed: %s", str(e))

    yield

    logger.info("==> [SHUTDOWN] Film Review Platform API Day4 shutting down")
    await close_redis()
    await engine.dispose()
    logger.info("==> [SHUTDOWN] Database engine connection pool and Redis disposed")


app = FastAPI(
    title="Film Review Platform API Day4",
    description="FastAPI API with Service Layer, Centralized Exception Handling, and Structured JSON Logging.",
    version="1.0.0",
    lifespan=lifespan,
)


access_logger = logging.getLogger("http_access")


# ---------------------------------------------------------
# CORS Middleware: Exclusively allow frontend origin (http://localhost:3000)
# Disallowing wildcard origins for strict browser security compliance.
# ---------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID", "X-Process-Time-Ms"],
)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    """
    Request-scoped middleware that captures or generates a unique request_id,
    measures request duration in milliseconds, propagates request_id into contextvars
    for structured logging, and attaches X-Request-ID and X-Process-Time-Ms headers.
    """
    req_id = (
        request.headers.get("X-Request-ID")
        or request.headers.get("X-Trace-ID")
        or str(uuid.uuid4())
    )
    token = request_id_ctx.set(req_id)
    start_time = time.perf_counter()

    try:
        response = await call_next(request)
        process_time_ms = (time.perf_counter() - start_time) * 1000.0

        response.headers["X-Request-ID"] = req_id
        response.headers["X-Process-Time-Ms"] = f"{process_time_ms:.2f}"

        raw_auth = request.headers.get("authorization")
        auth_preview = (raw_auth[:30] + "...") if raw_auth else "None"
        full_path = f"{request.url.path}?{request.url.query}" if request.url.query else request.url.path

        access_logger.info(
            f"HTTP {request.method} {full_path} -> {response.status_code} [{process_time_ms:.2f}ms] | Request-ID: {req_id} | Authorization: {auth_preview}"
        )
        return response

    finally:
        request_id_ctx.reset(token)


# Register centralized domain exception handlers
register_exception_handlers(app)


@app.get("/health", tags=["Health"], summary="Health check endpoint")
async def health_check(response: Response) -> Dict[str, Any]:
    db_status = "connected"
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
    except Exception as e:
        db_status = f"disconnected ({e})"

    redis_status = "connected"
    try:
        await redis_client.ping()
    except Exception as e:
        redis_status = f"disconnected ({e})"

    return {
        "status": "ok",
        "database": db_status,
        "redis": redis_status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# Register all routers under /api/v1 prefix
app.include_router(film_routes.router, prefix="/api/v1")
app.include_router(review_routes.router, prefix="/api/v1")
app.include_router(auth_routes.router, prefix="/api/v1")
app.include_router(storage_routes.router, prefix="/api/v1")

# Register server-rendered HTML UI router under /ui prefix
app.include_router(ui_routes.router, prefix="/ui")

# Also include routes without prefix so /films, /reviews, /logout, etc. are accessible directly
app.include_router(film_routes.router, include_in_schema=False)
app.include_router(review_routes.router, include_in_schema=False)
app.include_router(auth_routes.router, include_in_schema=False)
app.include_router(storage_routes.router, include_in_schema=False)

