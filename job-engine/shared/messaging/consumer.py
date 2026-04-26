import asyncio
import time
import traceback
from abc import ABC, abstractmethod

import aio_pika
from aio_pika.abc import AbstractIncomingMessage

from shared.exceptions import JobEngineError, ValidationError
from shared.messaging.schemas import TaskMessage


class BaseConsumer(ABC):
    def __init__(self, amqp_url: str, queue_name: str, prefetch_count: int = 1, logger=None):
        self._amqp_url = amqp_url
        self._queue_name = queue_name
        self._prefetch_count = prefetch_count
        self._logger = logger
        self._connection: aio_pika.abc.AbstractRobustConnection | None = None
        self._channel: aio_pika.abc.AbstractChannel | None = None
        self._running = False

    @abstractmethod
    async def handle(self, message: TaskMessage) -> dict:
        ...

    async def start(self) -> None:
        self._running = True
        self._connection = await aio_pika.connect_robust(self._amqp_url)
        self._channel = await self._connection.channel()
        await self._channel.set_qos(prefetch_count=self._prefetch_count)
        queue = await self._channel.declare_queue(self._queue_name, passive=True)

        async with queue.iterator() as queue_iter:
            async for raw_message in queue_iter:
                if not self._running:
                    break
                await self._process(raw_message)

    async def stop(self) -> None:
        self._running = False
        if self._connection and not self._connection.is_closed:
            await self._connection.close()

    async def _process(self, raw_message: AbstractIncomingMessage) -> None:
        try:
            await self._handle_message(raw_message)
        except Exception as exc:
            self._logger.critical(
                "Bug in consumer processing wrapper",
                error=str(exc),
                traceback=traceback.format_exc(),
            )

    async def _handle_message(self, raw_message: AbstractIncomingMessage) -> None:
        # Step 1 — Parse
        try:
            message = TaskMessage.model_validate_json(raw_message.body)
        except Exception:
            self._logger.error(
                "Unparseable message",
                raw_body=raw_message.body[:500].decode(errors="replace"),
            )
            await raw_message.nack(requeue=False)
            return

        # Step 2 — Retry gate
        if message.retry_count >= message.max_retries:
            self._logger.error(
                "Max retries exceeded, routing to DLQ",
                task_id=message.task_id,
                task_type=message.task_type,
                retry_count=message.retry_count,
                source_service=message.source_service,
                payload=message.payload,
            )
            await raw_message.nack(requeue=False)
            return

        # Step 3 — Execute
        start = time.monotonic()
        try:
            result = await self.handle(message)
            duration_ms = int((time.monotonic() - start) * 1000)
            await raw_message.ack()

            if message.reply_to:
                from shared.redis.client import AsyncRedisClient  # avoid circular at module load
                # reply_to redis client must be passed by subclass or set on self
                if hasattr(self, "_redis") and self._redis is not None:
                    import json
                    await self._redis.set(message.reply_to, json.dumps(result), ttl_seconds=3600)

            self._logger.info(
                "Task completed",
                task_id=message.task_id,
                task_type=message.task_type,
                duration_ms=duration_ms,
            )

            if hasattr(self, "_db") and self._db is not None:
                asyncio.create_task(
                    self._db.write_activity(
                        service=message.source_service,
                        action=message.task_type,
                        entity_type="task",
                        entity_id=None,
                        status="success",
                        payload=message.payload,
                        result=result,
                        duration_ms=duration_ms,
                        task_id=message.task_id,
                    )
                )

        # Step 4 — Error handling
        except JobEngineError as exc:
            message.retry_count += 1
            retries_remaining = message.max_retries - message.retry_count
            self._logger.warning(
                "Task failed, will retry",
                task_id=message.task_id,
                error_code=exc.error_code,
                retry_count=message.retry_count,
                retries_remaining=retries_remaining,
            )
            if retries_remaining > 0:
                await raw_message.nack(requeue=True)
            else:
                await raw_message.nack(requeue=False)

            if hasattr(self, "_db") and self._db is not None:
                duration_ms = int((time.monotonic() - start) * 1000)
                asyncio.create_task(
                    self._db.write_activity(
                        service=message.source_service,
                        action=message.task_type,
                        entity_type="task",
                        entity_id=None,
                        status="failed",
                        payload=message.payload,
                        result=None,
                        duration_ms=duration_ms,
                        error=exc.message,
                        task_id=message.task_id,
                    )
                )

        except Exception as exc:
            duration_ms = int((time.monotonic() - start) * 1000)
            self._logger.critical(
                "Unrecoverable error",
                task_id=message.task_id,
                task_type=message.task_type,
                payload=message.payload,
                traceback=traceback.format_exc(),
            )
            await raw_message.nack(requeue=False)

            if hasattr(self, "_db") and self._db is not None:
                asyncio.create_task(
                    self._db.write_activity(
                        service=message.source_service,
                        action=message.task_type,
                        entity_type="task",
                        entity_id=None,
                        status="failed",
                        payload=message.payload,
                        result=None,
                        duration_ms=duration_ms,
                        error=str(exc),
                        task_id=message.task_id,
                    )
                )
