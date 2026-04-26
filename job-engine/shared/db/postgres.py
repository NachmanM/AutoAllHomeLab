import asyncio
import traceback
from typing import Any

import asyncpg

from shared.exceptions import ExternalServiceError


class AsyncPostgresPool:
    def __init__(self, logger=None):
        self._pool: asyncpg.Pool | None = None
        self._logger = logger

    async def connect(self, dsn: str, min_size: int = 2, max_size: int = 10) -> None:
        self._pool = await asyncpg.create_pool(dsn, min_size=min_size, max_size=max_size)

    async def disconnect(self) -> None:
        if self._pool:
            await self._pool.close()

    def _check(self) -> asyncpg.Pool:
        if self._pool is None:
            raise ExternalServiceError("Postgres pool not connected.", service_name="postgres")
        return self._pool

    async def execute(self, query: str, *args: Any) -> None:
        try:
            await self._check().execute(query, *args)
        except asyncpg.PostgresError as exc:
            raise ExternalServiceError(f"Postgres execute failed: {exc}", service_name="postgres") from exc

    async def fetch(self, query: str, *args: Any) -> list[dict]:
        try:
            rows = await self._check().fetch(query, *args)
            return [dict(row) for row in rows]
        except asyncpg.PostgresError as exc:
            raise ExternalServiceError(f"Postgres fetch failed: {exc}", service_name="postgres") from exc

    async def fetchrow(self, query: str, *args: Any) -> dict | None:
        try:
            row = await self._check().fetchrow(query, *args)
            return dict(row) if row else None
        except asyncpg.PostgresError as exc:
            raise ExternalServiceError(f"Postgres fetchrow failed: {exc}", service_name="postgres") from exc

    async def write_activity(
        self,
        service: str,
        action: str,
        entity_type: str | None,
        entity_id: str | None,
        status: str,
        payload: dict | None,
        result: dict | None,
        duration_ms: int | None,
        error: str | None = None,
        request_id: str | None = None,
        task_id: str | None = None,
    ) -> None:
        import json

        try:
            await self._check().execute(
                """
                INSERT INTO activity_log
                    (service, action, entity_type, entity_id, status,
                     payload, result, duration_ms, error, request_id, task_id)
                VALUES ($1, $2, $3, $4::uuid, $5, $6::jsonb, $7::jsonb, $8, $9, $10, $11)
                """,
                service,
                action,
                entity_type,
                entity_id,
                status,
                json.dumps(payload) if payload is not None else None,
                json.dumps(result) if result is not None else None,
                duration_ms,
                error,
                request_id,
                task_id,
            )
        except Exception as exc:
            if self._logger:
                self._logger.error(
                    "Failed to write activity log",
                    error=str(exc),
                    traceback=traceback.format_exc(),
                )
