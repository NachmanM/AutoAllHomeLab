import asyncio

from models.schemas import ExampleTaskPayload


async def handle_example_task(payload: dict, logger) -> dict:
    data = ExampleTaskPayload.model_validate(payload)
    logger.info("Task started", task="example")

    await asyncio.sleep(1)  # TODO: implement — real logic goes here

    logger.info("Task completed", task="example")
    return {"output": "example result", "input_echo": data.model_dump()}
