import asyncio
import time
import uuid

from fastapi import APIRouter, Request

from handlers.example_handler import handle_example_task
from models.schemas import ExampleTaskPayload
from shared.http import make_success
from shared.messaging.schemas import TaskMessage

router = APIRouter(prefix="/tasks")


@router.post("/sync")
async def sync_task(payload: ExampleTaskPayload, request: Request):
    start = time.monotonic()
    result = await handle_example_task(payload.model_dump(), request.app.state.logger)
    duration_ms = int((time.monotonic() - start) * 1000)

    asyncio.create_task(
        request.app.state.db.write_activity(
            service=request.app.state.config.SERVICE_NAME,
            action="example_task_sync",
            entity_type="task",
            entity_id=None,
            status="success",
            payload=payload.model_dump(),
            result=result,
            duration_ms=duration_ms,
            request_id=getattr(request.state, "request_id", ""),
        )
    )

    return make_success(
        data=result,
        service=request.app.state.config.SERVICE_NAME,
        request_id=getattr(request.state, "request_id", ""),
        duration_ms=duration_ms,
    )


@router.post("/async")
async def async_task(payload: ExampleTaskPayload, request: Request):
    start = time.monotonic()
    task_id = str(uuid.uuid4())

    message = TaskMessage(
        task_id=task_id,
        task_type="example_task",
        payload=payload.model_dump(),
        reply_to=f"result:{task_id}",
        source_service=request.app.state.config.SERVICE_NAME,
    )

    await request.app.state.publisher.publish(message, routing_key="task.example")
    duration_ms = int((time.monotonic() - start) * 1000)

    return make_success(
        data={"task_id": task_id, "status": "queued"},
        service=request.app.state.config.SERVICE_NAME,
        request_id=getattr(request.state, "request_id", ""),
        duration_ms=duration_ms,
    )


@router.get("/{task_id}/result")
async def get_result(task_id: str, request: Request):
    start = time.monotonic()
    value = await request.app.state.redis.get(f"result:{task_id}")
    duration_ms = int((time.monotonic() - start) * 1000)

    if value is None:
        data = {"status": "pending"}
    else:
        import json
        data = json.loads(value)

    return make_success(
        data=data,
        service=request.app.state.config.SERVICE_NAME,
        request_id=getattr(request.state, "request_id", ""),
        duration_ms=duration_ms,
    )
