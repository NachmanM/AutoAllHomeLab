FROM python:3.12-slim AS builder

WORKDIR /build

RUN pip install uv

COPY shared/ /shared/
RUN pip install -e /shared

COPY services/example-worker/pyproject.toml .
RUN uv sync --frozen

# ── runtime ──────────────────────────────────────────
FROM python:3.12-slim

WORKDIR /app

COPY --from=builder /build/.venv /app/.venv
COPY --from=builder /shared /shared

COPY services/example-worker/ /app/

RUN useradd -m -u 1001 appuser && chown -R appuser /app /shared
USER appuser

ENV PATH="/app/.venv/bin:$PATH" PYTHONPATH="/shared"

HEALTHCHECK --interval=60s --timeout=10s --start-period=30s \
  CMD python -c "\
import redis.asyncio as redis, asyncio, os, sys\n\
async def check():\n\
    r = redis.from_url(os.environ['REDIS_URL'])\n\
    v = await r.get(f'heartbeat:{os.environ[\"SERVICE_NAME\"]}')\n\
    await r.aclose()\n\
    sys.exit(0 if v else 1)\n\
asyncio.run(check())"

CMD ["python", "main.py"]
