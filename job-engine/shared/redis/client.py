import asyncio
import json
from datetime import datetime, timezone

import redis.asyncio as redis

from shared.exceptions import ExternalServiceError


class AsyncRedisClient:
    def __init__(self, redis_url: str, logger=None):
        self._redis_url = redis_url
        self._logger = logger
        self._client: redis.Redis | None = None

    async def connect(self) -> None:
        self._client = redis.from_url(self._redis_url, decode_responses=True)

    async def close(self) -> None:
        if self._client:
            await self._client.aclose()

    def _check(self) -> redis.Redis:
        if self._client is None:
            raise ExternalServiceError("Redis client not connected.", service_name="redis")
        return self._client

    async def get(self, key: str) -> str | None:
        try:
            value = await self._check().get(key)
            if self._logger:
                self._logger.debug("Redis GET", key=key, hit=value is not None)
            return value
        except redis.RedisError as exc:
            raise ExternalServiceError(f"Redis GET failed: {exc}", service_name="redis") from exc

    async def set(self, key: str, value: str, ttl_seconds: int = 3600) -> None:
        try:
            await self._check().set(key, value, ex=ttl_seconds)
            if self._logger:
                self._logger.debug("Redis SET", key=key, ttl=ttl_seconds)
        except redis.RedisError as exc:
            raise ExternalServiceError(f"Redis SET failed: {exc}", service_name="redis") from exc

    async def publish(self, channel: str, message: str) -> None:
        try:
            await self._check().publish(channel, message)
            if self._logger:
                self._logger.debug("Redis PUBLISH", channel=channel)
        except redis.RedisError as exc:
            raise ExternalServiceError(f"Redis PUBLISH failed: {exc}", service_name="redis") from exc

    async def wait_for_result(self, key: str, timeout_seconds: int = 60) -> dict | None:
        elapsed = 0
        while elapsed < timeout_seconds:
            value = await self.get(key)
            if value is not None:
                return json.loads(value)
            await asyncio.sleep(2)
            elapsed += 2
        return None

    async def delete(self, key: str) -> None:
        try:
            await self._check().delete(key)
            if self._logger:
                self._logger.debug("Redis DELETE", key=key)
        except redis.RedisError as exc:
            raise ExternalServiceError(f"Redis DELETE failed: {exc}", service_name="redis") from exc

    async def set_heartbeat(self, service_name: str) -> None:
        timestamp = datetime.now(timezone.utc).isoformat()
        await self.set(f"heartbeat:{service_name}", timestamp, ttl_seconds=120)
        if self._logger:
            self._logger.debug("Heartbeat set", service=service_name)
