import asyncio
import signal
import sys

from config import settings
from consumer import ExampleConsumer
from shared.db import AsyncPostgresPool
from shared.logging import get_logger
from shared.redis import AsyncRedisClient


async def heartbeat_loop(redis_client: AsyncRedisClient, service_name: str, interval: int, shutdown_event: asyncio.Event) -> None:
    while not shutdown_event.is_set():
        await redis_client.set_heartbeat(service_name)
        await asyncio.sleep(interval)


async def main() -> None:
    logger = get_logger(settings.SERVICE_NAME)

    redis = AsyncRedisClient(settings.REDIS_URL, logger=logger)
    await redis.connect()

    db = AsyncPostgresPool(logger=logger)
    await db.connect(settings.POSTGRES_DSN)

    consumer = ExampleConsumer(
        amqp_url=settings.AMQP_URL,
        queue_name=settings.QUEUE_NAME,
        prefetch_count=settings.PREFETCH_COUNT,
        logger=logger,
    )
    consumer._redis = redis
    consumer._db = db

    shutdown_event = asyncio.Event()

    def _handle_signal(sig):
        logger.info("Shutdown signal received", signal=sig.name)
        shutdown_event.set()
        asyncio.create_task(_shutdown(consumer))

    async def _shutdown(c: ExampleConsumer) -> None:
        await asyncio.sleep(0)
        await c.stop()
        loop = asyncio.get_running_loop()
        loop.call_later(30, lambda: sys.exit(0))

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, _handle_signal, sig)

    logger.info("Worker started", service=settings.SERVICE_NAME, queue=settings.QUEUE_NAME)

    try:
        await asyncio.gather(
            consumer.start(),
            heartbeat_loop(redis, settings.SERVICE_NAME, settings.HEARTBEAT_INTERVAL_SECONDS, shutdown_event),
        )
    finally:
        await redis.close()
        await db.disconnect()
        logger.info("Worker stopped cleanly", service=settings.SERVICE_NAME)


if __name__ == "__main__":
    asyncio.run(main())
