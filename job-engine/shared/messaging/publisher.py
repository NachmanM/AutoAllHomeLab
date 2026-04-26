import json
from types import TracebackType
from typing import Self

import aio_pika
from aio_pika import DeliveryMode, ExchangeType, Message

from shared.exceptions import QueueError
from shared.messaging.schemas import TaskMessage


class AsyncRabbitMQPublisher:
    def __init__(self, amqp_url: str, exchange_name: str, logger):
        self._amqp_url = amqp_url
        self._exchange_name = exchange_name
        self._logger = logger
        self._connection: aio_pika.abc.AbstractRobustConnection | None = None
        self._channel: aio_pika.abc.AbstractChannel | None = None
        self._exchange: aio_pika.abc.AbstractExchange | None = None

    async def connect(self) -> None:
        self._connection = await aio_pika.connect_robust(self._amqp_url)
        self._channel = await self._connection.channel()
        self._exchange = await self._channel.declare_exchange(
            self._exchange_name,
            ExchangeType.TOPIC,
            durable=True,
            passive=True,
        )

    async def publish(self, message: TaskMessage, routing_key: str) -> None:
        if self._exchange is None:
            raise QueueError("Publisher not connected. Call connect() first.")

        body = message.model_dump_json().encode()
        amqp_message = Message(
            body=body,
            delivery_mode=DeliveryMode.PERSISTENT,
            content_type="application/json",
        )

        try:
            await self._exchange.publish(amqp_message, routing_key=routing_key)
            self._logger.debug(
                "Message published",
                task_id=message.task_id,
                routing_key=routing_key,
            )
        except Exception as exc:
            self._logger.error(
                "Failed to publish message",
                task_id=message.task_id,
                routing_key=routing_key,
                error=str(exc),
            )
            raise QueueError(f"Failed to publish message: {exc}") from exc

    async def close(self) -> None:
        if self._connection and not self._connection.is_closed:
            await self._connection.close()

    async def __aenter__(self) -> Self:
        await self.connect()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        await self.close()
