import asyncio
import sys
import time

from config import settings
from shared.logging import get_logger
from steps.example_step import step_one, step_two


async def run() -> None:
    logger = get_logger(settings.SERVICE_NAME)
    logger.info("Job started", service=settings.SERVICE_NAME)
    start = time.monotonic()

    try:
        await step_one(logger)
        await step_two(logger)
        duration_ms = int((time.monotonic() - start) * 1000)
        logger.info("Job completed", duration_ms=duration_ms)
        sys.exit(0)
    except Exception as e:
        duration_ms = int((time.monotonic() - start) * 1000)
        logger.error("Job failed", error=str(e), exc_info=True, duration_ms=duration_ms)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(run())
