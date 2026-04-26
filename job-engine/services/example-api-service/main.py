import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from config import settings
from routers import health, tasks
from shared.db import AsyncPostgresPool
from shared.exceptions import JobEngineError, ValidationError
from shared.http import make_error
from shared.logging import get_logger
from shared.messaging import AsyncRabbitMQPublisher
from shared.redis import AsyncRedisClient


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger = get_logger(settings.SERVICE_NAME)
    app.state.config = settings
    app.state.logger = logger

    redis = AsyncRedisClient(settings.REDIS_URL, logger=logger)
    await redis.connect()
    app.state.redis = redis

    db = AsyncPostgresPool(logger=logger)
    await db.connect(settings.POSTGRES_DSN)
    app.state.db = db

    publisher = AsyncRabbitMQPublisher(settings.AMQP_URL, settings.EXCHANGE_NAME, logger)
    await publisher.connect()
    app.state.publisher = publisher

    logger.info("Service started", service=settings.SERVICE_NAME, port=settings.PORT)
    yield

    await publisher.close()
    await redis.close()
    await db.disconnect()
    logger.info("Service stopped", service=settings.SERVICE_NAME)


app = FastAPI(title=settings.SERVICE_NAME, lifespan=lifespan)


class RequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response


class TimingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.monotonic()
        response = await call_next(request)
        request.state.duration_ms = int((time.monotonic() - start) * 1000)
        return response


app.add_middleware(TimingMiddleware)
app.add_middleware(RequestIDMiddleware)


@app.exception_handler(JobEngineError)
async def job_engine_error_handler(request: Request, exc: JobEngineError):
    error_resp = make_error(
        exc,
        service=settings.SERVICE_NAME,
        request_id=getattr(request.state, "request_id", ""),
        duration_ms=getattr(request.state, "duration_ms", 0),
    )
    return JSONResponse(status_code=exc.http_status, content=error_resp.model_dump())


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    wrapped = ValidationError("Request validation failed", details={"errors": exc.errors()})
    error_resp = make_error(
        wrapped,
        service=settings.SERVICE_NAME,
        request_id=getattr(request.state, "request_id", ""),
        duration_ms=getattr(request.state, "duration_ms", 0),
    )
    return JSONResponse(status_code=422, content=error_resp.model_dump())


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    import traceback
    app.state.logger.critical(
        "Unhandled exception",
        traceback=traceback.format_exc(),
        path=request.url.path,
    )
    internal = JobEngineError("Internal server error")
    internal.http_status = 500
    internal.error_code = "INTERNAL_ERROR"
    error_resp = make_error(
        internal,
        service=settings.SERVICE_NAME,
        request_id=getattr(request.state, "request_id", ""),
        duration_ms=getattr(request.state, "duration_ms", 0),
    )
    return JSONResponse(status_code=500, content=error_resp.model_dump())


app.include_router(health.router)
app.include_router(tasks.router)
