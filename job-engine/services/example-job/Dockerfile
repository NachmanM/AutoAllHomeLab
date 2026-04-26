FROM python:3.12-slim AS builder

WORKDIR /build

RUN pip install uv

COPY shared/ /shared/
RUN pip install -e /shared

COPY services/example-job/pyproject.toml .
RUN uv sync --frozen

# ── runtime ──────────────────────────────────────────
FROM python:3.12-slim

WORKDIR /app

COPY --from=builder /build/.venv /app/.venv
COPY --from=builder /shared /shared

COPY services/example-job/ /app/

RUN useradd -m -u 1001 appuser && chown -R appuser /app /shared
USER appuser

ENV PATH="/app/.venv/bin:$PATH" PYTHONPATH="/shared"

CMD ["python", "main.py"]
