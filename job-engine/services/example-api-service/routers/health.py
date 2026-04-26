import time

from fastapi import APIRouter, Request

from shared.http import make_success

router = APIRouter()


@router.get("/health")
async def health(request: Request):
    start = time.monotonic()
    redis_status = "ok"
    postgres_status = "ok"
    rabbitmq_status = "ok"

    try:
        await request.app.state.redis._check().ping()
    except Exception:
        redis_status = "error"

    try:
        await request.app.state.db._check().fetchval("SELECT 1")
    except Exception:
        postgres_status = "error"

    try:
        if request.app.state.publisher._exchange is None:
            rabbitmq_status = "error"
    except Exception:
        rabbitmq_status = "error"

    failed = [s for s in [redis_status, postgres_status, rabbitmq_status] if s == "error"]
    if len(failed) == 0:
        overall = "healthy"
    elif len(failed) < 3:
        overall = "degraded"
    else:
        overall = "unhealthy"

    duration_ms = int((time.monotonic() - start) * 1000)
    return make_success(
        data={"redis": redis_status, "postgres": postgres_status, "rabbitmq": rabbitmq_status, "overall": overall},
        service=request.app.state.config.SERVICE_NAME,
        request_id=getattr(request.state, "request_id", ""),
        duration_ms=duration_ms,
    )
