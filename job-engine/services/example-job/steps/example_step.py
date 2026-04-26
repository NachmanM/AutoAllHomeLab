import asyncio


async def step_one(logger) -> None:
    logger.info("Step one started")
    await asyncio.sleep(1)  # TODO: implement — real logic goes here
    logger.info("Step one completed")


async def step_two(logger) -> None:
    logger.info("Step two started")
    await asyncio.sleep(1)  # TODO: implement — real logic goes here
    logger.info("Step two completed")
