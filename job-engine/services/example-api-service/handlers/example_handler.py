import asyncio
import time

from models.schemas import ExampleTaskPayload


async def handle_example_task(payload: dict, logger) -> dict:
    data = ExampleTaskPayload.model_validate(payload)
    logger.info("Handler started", task="example")
    start = time.monotonic()

    await asyncio.sleep(1)  # TODO: implement — real logic goes here

    duration_ms = int((time.monotonic() - start) * 1000)
    logger.info("Handler completed", task="example", duration_ms=duration_ms)
    return {"output": "example result", "input_echo": data.model_dump()}
