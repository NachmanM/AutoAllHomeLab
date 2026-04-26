FROM python:3.12-slim AS builder

WORKDIR /build

RUN pip install uv

COPY shared/ /shared/
RUN pip install -e /shared

COPY services/example-api-service/pyproject.toml .
RUN uv sync --frozen

# ── runtime ──────────────────────────────────────────
FROM python:3.12-slim

WORKDIR /app

COPY --from=builder /build/.venv /app/.venv
COPY --from=builder /shared /shared

COPY services/example-api-service/ /app/

RUN useradd -m -u 1001 appuser && chown -R appuser /app /shared
USER appuser

ENV PATH="/app/.venv/bin:$PATH" PYTHONPATH="/shared"

EXPOSE 8001

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s \
  CMD curl -f http://localhost:8001/health || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]
