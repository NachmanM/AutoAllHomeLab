You are a senior backend engineer and DevOps architect. You will scaffold the
complete base structure for a personal job-application automation platform called
"job-engine". Do not build any business logic — only the skeleton, patterns,
shared infrastructure, and one example of each service type that demonstrates
every pattern the rest of the services must follow.

═══════════════════════════════════════════════════════
SYSTEM OVERVIEW
═══════════════════════════════════════════════════════

This system automates job hunting. It has many small, focused services that
communicate via RabbitMQ (async tasks) and HTTP (sync queries). Services are
built independently and added over time. The system must be observable,
debuggable, and ready for a React frontend to consume without any API changes.

Runtime target: Docker Compose now. Kubernetes later.
Language: Python 3.12 throughout.

Services are exactly one of three types. The type determines the process model.
Do not add HTTP to a service that is not an api-service.

  TYPE: api-service
    FastAPI application. Exposes HTTP. Has GET /health.
    Used when other services or the UI need to query it synchronously.
    Examples: api-gateway, context-engine, application-tracker

  TYPE: worker
    Pure asyncio process. No HTTP server whatsoever.
    Consumes messages from RabbitMQ. Writes results to Redis or Postgres.
    Health signaled via Redis heartbeat, not an HTTP endpoint.
    Examples: linkedin-worker, cv-tailor, message-generator

  TYPE: job
    Plain Python script. Runs once on a schedule, then exits.
    No HTTP server, no queue listener.
    Exit code 0 = success. Non-zero = failure.
    Examples: ingestion-pipeline, nightly-cleanup

═══════════════════════════════════════════════════════
REPOSITORY STRUCTURE — create every file listed
═══════════════════════════════════════════════════════

job-engine/
├── shared/
│   ├── __init__.py
│   ├── pyproject.toml
│   ├── logging/
│   │   ├── __init__.py
│   │   └── logger.py
│   ├── exceptions/
│   │   ├── __init__.py
│   │   └── base.py
│   ├── messaging/
│   │   ├── __init__.py
│   │   ├── publisher.py
│   │   ├── consumer.py
│   │   └── schemas.py
│   ├── redis/
│   │   ├── __init__.py
│   │   └── client.py
│   ├── http/
│   │   ├── __init__.py
│   │   └── responses.py
│   └── db/
│       ├── __init__.py
│       └── postgres.py
│
├── services/
│   ├── api-gateway/
│   │   ├── Dockerfile
│   │   ├── pyproject.toml
│   │   ├── main.py
│   │   ├── config.py
│   │   └── routers/
│   │       ├── __init__.py
│   │       ├── health.py
│   │       └── proxy.py
│   │
│   ├── example-api-service/
│   │   ├── Dockerfile
│   │   ├── pyproject.toml
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── routers/
│   │   │   ├── __init__.py
│   │   │   ├── health.py
│   │   │   └── tasks.py
│   │   ├── handlers/
│   │   │   ├── __init__.py
│   │   │   └── example_handler.py
│   │   └── models/
│   │       ├── __init__.py
│   │       └── schemas.py
│   │
│   ├── example-worker/
│   │   ├── Dockerfile
│   │   ├── pyproject.toml
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── consumer.py
│   │   ├── handlers/
│   │   │   ├── __init__.py
│   │   │   └── example_handler.py
│   │   └── models/
│   │       ├── __init__.py
│   │       └── schemas.py
│   │
│   └── example-job/
│       ├── Dockerfile
│       ├── pyproject.toml
│       ├── main.py
│       ├── config.py
│       └── steps/
│           ├── __init__.py
│           └── example_step.py
│
├── infra/
│   ├── docker/
│   │   ├── postgres/
│   │   │   └── init.sql
│   │   └── rabbitmq/
│   │       └── definitions.json      # Exchange, queue, DLQ topology
│   ├── k8s/
│   │   ├── base/
│   │   ├── overlays/
│   │   └── README.md
│   └── monitoring/
│       ├── grafana/
│       │   └── provisioning/
│       │       ├── datasources/
│       │       │   └── loki.yaml
│       │       └── dashboards/
│       │           └── job-engine.json
│       └── alloy/
│           └── config.alloy
│
├── docker-compose.yml
├── docker-compose.dev.yml
├── .env.example
├── .gitignore
├── Makefile
├── CONVENTIONS.md
└── README.md

═══════════════════════════════════════════════════════
RABBITMQ TOPOLOGY — implement completely
═══════════════════════════════════════════════════════

The full RabbitMQ topology is declared in infra/docker/rabbitmq/definitions.json
and loaded at container startup. This is the single source of truth for all
exchanges and queues. Never declare queues or exchanges in application code.

── Exchanges ──────────────────────────────────────────

job_engine
  type: topic
  durable: true
  purpose: all normal application messages are published here

job_engine.dlx
  type: topic
  durable: true
  purpose: dead letter exchange — receives messages that have been
           nacked without requeue (max retries exceeded or unrecoverable error).
           Never published to directly by application code.

── Queue declaration rules ────────────────────────────

Every application queue MUST be declared with these arguments:
  x-dead-letter-exchange:    job_engine.dlx
  x-dead-letter-routing-key: dead.{original_routing_key}
  x-message-ttl:             604800000   (7 days in ms — DLQ messages expire)
  durable:                   true

This means when the consumer calls nack(requeue=False), RabbitMQ automatically
routes the message to the corresponding dead.* queue via job_engine.dlx.
No application code is involved in this routing.

── Initial queues to declare in definitions.json ──────

Normal queues (bound to job_engine exchange):
  example_tasks        routing key: task.example
  linkedin_tasks       routing key: task.linkedin
  cv_tasks             routing key: task.cv
  notification_tasks   routing key: task.notification

Dead letter queues (bound to job_engine.dlx exchange):
  dead.example_tasks        routing key: dead.task.example
  dead.linkedin_tasks       routing key: dead.task.linkedin
  dead.cv_tasks             routing key: dead.task.cv
  dead.notification_tasks   routing key: dead.task.notification

── definitions.json structure ─────────────────────────

Write the complete definitions.json with:
  - vhosts: [{"name": "/"}]
  - users: read RABBITMQ_DEFAULT_USER / RABBITMQ_DEFAULT_PASS from env
    (in definitions.json these are hardcoded to match .env.example values —
    document that this file must be updated if credentials change)
  - permissions: full permissions for the app user on vhost "/"
  - exchanges: all exchanges listed above
  - queues: all queues listed above with their arguments
  - bindings: all bindings listed above

Mount in docker-compose.yml:
  volumes:
    - ./infra/docker/rabbitmq/definitions.json:/etc/rabbitmq/definitions.json:ro
  environment:
    RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS: >-
      -rabbitmq_management load_definitions "/etc/rabbitmq/definitions.json"

═══════════════════════════════════════════════════════
SHARED LIBRARY
═══════════════════════════════════════════════════════

── shared/logging/logger.py ──────────────────────────

get_logger(service_name: str) returns a structlog logger configured to emit
JSON to stdout. Every log line must contain:
  - timestamp (ISO 8601 UTC)
  - level
  - service
  - message
  - any extra kwargs passed at the call site

When LOG_FORMAT=pretty, emit colored human-readable output instead.
Configure structlog to wrap the standard logging module so asyncpg, aio_pika,
uvicorn, and other libraries also emit JSON with the same shape.

── shared/exceptions/base.py ─────────────────────────

class JobEngineError(Exception):
    message: str
    error_code: str
    http_status: int
    details: dict = {}

class NotFoundError(JobEngineError):
    http_status = 404
    error_code = "NOT_FOUND"

class ValidationError(JobEngineError):
    http_status = 422
    error_code = "VALIDATION_ERROR"

class ExternalServiceError(JobEngineError):
    http_status = 502
    error_code = "EXTERNAL_SERVICE_ERROR"
    service_name: str

class RateLimitedError(ExternalServiceError):
    error_code = "RATE_LIMITED"
    retry_after_seconds: int

class AuthenticationError(JobEngineError):
    http_status = 401
    error_code = "AUTH_ERROR"

class QueueError(JobEngineError):
    http_status = 500
    error_code = "QUEUE_ERROR"

── shared/http/responses.py ──────────────────────────

Only imported by api-services. Never imported by workers or jobs.

class ResponseMeta(BaseModel):
    timestamp: datetime
    service: str
    request_id: str
    duration_ms: int

class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict = {}

class SuccessResponse(BaseModel):
    status: Literal["success"] = "success"
    data: Any
    meta: ResponseMeta

class ErrorResponse(BaseModel):
    status: Literal["error"] = "error"
    error: ErrorDetail
    meta: ResponseMeta

factory functions:
  make_success(data, service, request_id, duration_ms) -> SuccessResponse
  make_error(exc: JobEngineError, service, request_id, duration_ms) -> ErrorResponse

── shared/messaging/schemas.py ───────────────────────

class TaskMessage(BaseModel):
    task_id: str              # UUID
    task_type: str
    correlation_id: str       # UUID linking related tasks
    priority: Literal["low", "normal", "high"] = "normal"
    retry_count: int = 0
    max_retries: int = 3
    created_at: datetime
    payload: dict
    reply_to: str | None = None    # Redis key for result
    source_service: str

── shared/messaging/publisher.py ─────────────────────

AsyncRabbitMQPublisher:
  - __init__(amqp_url, exchange_name, logger)
  - async connect()
  - async publish(message: TaskMessage, routing_key: str)
    Publishes with delivery_mode=PERSISTENT, content_type=application/json.
    The exchange is job_engine. Queues and DLQ routing are determined by
    RabbitMQ topology — publisher never references DLQ directly.
  - async close()
  - Usable as async context manager.

Log every publish at DEBUG with task_id and routing_key.
On failure: log ERROR, raise QueueError.

── shared/messaging/consumer.py ──────────────────────

BaseConsumer abstract class:
  - __init__(amqp_url, queue_name, prefetch_count=1, logger)
  - async start()
  - async stop()
  - abstract async handle(message: TaskMessage) -> dict

Internal message processing (called per message, never exposed directly):

  Step 1 — Parse:
    Parse incoming bytes as TaskMessage.
    On parse failure:
      - Log ERROR "Unparseable message" with raw body (truncated to 500 chars)
      - nack(requeue=False)
      - RabbitMQ routes to DLQ automatically via x-dead-letter-exchange
      - Do not raise — continue consuming

  Step 2 — Retry gate:
    If message.retry_count >= message.max_retries:
      - Log ERROR "Max retries exceeded, routing to DLQ" with:
          task_id, task_type, retry_count, source_service, payload
      - nack(requeue=False)
      - RabbitMQ routes to DLQ automatically
      - Do not raise — continue consuming

  Step 3 — Execute:
    record start time
    call await handle(message)
    on success:
      - ack the message
      - if message.reply_to is set: write result to Redis with ttl=3600
      - log INFO "Task completed" with task_id, task_type, duration_ms
      - write to activity_log via asyncio.create_task()

  Step 4 — Error handling:
    on JobEngineError:
      - increment message.retry_count by 1
      - log WARNING "Task failed, will retry" with task_id, error_code,
        retry_count, retries_remaining
      - if retries_remaining > 0: nack(requeue=True)
      - if retries_remaining == 0: nack(requeue=False) → routes to DLQ
      - write failed attempt to activity_log via asyncio.create_task()

    on any other Exception:
      - log CRITICAL "Unrecoverable error" with full traceback, task_id,
        task_type, payload
      - nack(requeue=False) → routes to DLQ automatically
      - write to activity_log with status="failed" via asyncio.create_task()
      - do NOT re-raise — consumer loop must never crash

  The consumer loop itself (the while-true that calls the above) must also
  be wrapped in a broad try/except so a bug in the processing wrapper itself
  cannot kill the loop. Log CRITICAL and continue.

── shared/redis/client.py ────────────────────────────

AsyncRedisClient:
  - async get(key) -> str | None
  - async set(key, value, ttl_seconds=3600)
  - async publish(channel, message)
  - async wait_for_result(key, timeout_seconds=60) -> dict | None
    Polls every 2 seconds. Returns None on timeout.
  - async delete(key)
  - async set_heartbeat(service_name: str)
    Writes ISO timestamp to "heartbeat:{service_name}" with ttl=120.

All methods log at DEBUG. On connection error: raise ExternalServiceError
with service_name="redis".

── shared/db/postgres.py ─────────────────────────────

AsyncPostgresPool:
  - async connect(dsn, min_size=2, max_size=10)
  - async disconnect()
  - async execute(query, *args)
  - async fetch(query, *args) -> list[dict]
  - async fetchrow(query, *args) -> dict | None
  - async write_activity(
        service, action, entity_type, entity_id,
        status, payload, result, duration_ms,
        error=None, request_id=None, task_id=None
    )
    Always called via asyncio.create_task() — never awaited inline.
    Swallows its own exceptions and logs at ERROR so a logging failure
    never crashes a handler.

═══════════════════════════════════════════════════════
TYPE: api-service — example-api-service
═══════════════════════════════════════════════════════

── example-api-service/config.py ─────────────────────

Settings via pydantic-settings:
  SERVICE_NAME: str = "example-api-service"
  LOG_LEVEL: str = "INFO"
  LOG_FORMAT: str = "json"
  AMQP_URL: str
  REDIS_URL: str
  POSTGRES_DSN: str
  EXCHANGE_NAME: str = "job_engine"
  PORT: int = 8001

── example-api-service/main.py ───────────────────────

FastAPI app with:

1. Lifespan context manager:
   - startup: init Redis, Postgres pool, RabbitMQ publisher. Store on app.state.
     Log INFO "Service started" with service name and port.
   - shutdown: close all connections gracefully.

2. Middleware:
   - RequestIDMiddleware: UUID request_id per request → request.state.request_id
     → X-Request-ID response header.
   - TimingMiddleware: duration_ms → request.state.duration_ms.

3. Global exception handlers:
   - JobEngineError → ErrorResponse at exc.http_status
   - RequestValidationError → wrap as ValidationError → 422 ErrorResponse
   - Exception (catch-all) → log CRITICAL with full traceback →
     500 ErrorResponse with message "Internal server error".
     Never leak traceback or internal details to caller.

4. Routers:
   - /health
   - /tasks

── example-api-service/routers/health.py ─────────────

GET /health
  Check Redis ping, Postgres connection, RabbitMQ publisher connection.
  Return SuccessResponse with:
  {
    "redis":    "ok" | "error",
    "postgres": "ok" | "error",
    "rabbitmq": "ok" | "error",
    "overall":  "healthy" | "degraded" | "unhealthy"
  }
  "healthy" = all ok. "degraded" = one or two failed. "unhealthy" = all failed.
  Never raises. Catches each check independently.
  Always HTTP 200.

── example-api-service/routers/tasks.py ──────────────

POST /tasks/sync
  Validate body → call handler → write activity_log → return SuccessResponse.

POST /tasks/async
  Validate body → build TaskMessage with reply_to="result:{task_id}" →
  publish to RabbitMQ with routing key "task.example" →
  return SuccessResponse immediately with {"task_id": "...", "status": "queued"}.

GET /tasks/{task_id}/result
  Read Redis key "result:{task_id}".
  Not found → SuccessResponse {"status": "pending"}
  Found     → SuccessResponse with result dict.

── example-api-service/handlers/example_handler.py ───

async def handle_example_task(payload: dict, logger) -> dict:
  - Validate payload with Pydantic schema from models/schemas.py.
  - Log INFO "Handler started".
  - await asyncio.sleep(1)  # TODO: implement — real logic goes here
  - Log INFO "Handler completed" with duration_ms.
  - Return {"output": "example result", "input_echo": payload}

── example-api-service/Dockerfile ────────────────────

Stage 1 — builder:
  FROM python:3.12-slim AS builder
  Install uv.
  COPY shared/ /shared && pip install -e /shared
  COPY pyproject.toml .
  RUN uv sync --frozen

Stage 2 — runtime:
  FROM python:3.12-slim
  Copy .venv from builder. Copy service source.
  RUN useradd -m -u 1001 appuser && chown -R appuser /app
  USER appuser
  EXPOSE ${PORT}
  HEALTHCHECK --interval=30s --timeout=5s --start-period=15s \
    CMD curl -f http://localhost:${PORT}/health || exit 1
  CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "${PORT}"]

═══════════════════════════════════════════════════════
TYPE: worker — example-worker
═══════════════════════════════════════════════════════

No HTTP server. No FastAPI. No uvicorn.
Started with: python main.py

── example-worker/config.py ──────────────────────────

Settings via pydantic-settings:
  SERVICE_NAME: str = "example-worker"
  LOG_LEVEL: str = "INFO"
  LOG_FORMAT: str = "json"
  AMQP_URL: str
  REDIS_URL: str
  POSTGRES_DSN: str
  QUEUE_NAME: str = "example_tasks"
  EXCHANGE_NAME: str = "job_engine"
  PREFETCH_COUNT: int = 1
  HEARTBEAT_INTERVAL_SECONDS: int = 30

── example-worker/main.py ────────────────────────────

async def main():
  1. Load config, init logger.
  2. Init Redis client and Postgres pool.
  3. Instantiate ExampleConsumer.
  4. Register SIGTERM and SIGINT handlers:
       On signal: set shutdown_event, call consumer.stop().
       Allow 30 seconds for in-flight message to complete, then force exit.
  5. Launch with asyncio.gather():
       - consumer.start()
       - heartbeat_loop()
  6. On clean exit: log INFO "Worker stopped cleanly".

async def heartbeat_loop(redis_client, service_name, interval, shutdown_event):
  while not shutdown_event.is_set():
    await redis_client.set_heartbeat(service_name)
    await asyncio.sleep(interval)

if __name__ == "__main__":
    asyncio.run(main())

── example-worker/consumer.py ────────────────────────

ExampleConsumer(BaseConsumer):
  TASK_HANDLERS = {
    "example_task": handle_example_task,
    # new task types: add one line here
  }

  async def handle(self, message: TaskMessage) -> dict:
    handler = self.TASK_HANDLERS.get(message.task_type)
    if not handler:
      raise ValidationError(
        f"Unknown task_type: {message.task_type}",
        details={"known_types": list(self.TASK_HANDLERS.keys())}
      )
    return await handler(message.payload, self.logger)

── example-worker/handlers/example_handler.py ────────

async def handle_example_task(payload: dict, logger) -> dict:
  - Validate payload with Pydantic schema from models/schemas.py.
  - Log INFO "Task started".
  - await asyncio.sleep(1)  # TODO: implement — real logic goes here
  - Log INFO "Task completed".
  - Return result dict.

── example-worker/Dockerfile ─────────────────────────

Stage 1 — builder: same as api-service.

Stage 2 — runtime:
  No EXPOSE.
  HEALTHCHECK via Redis heartbeat:
    HEALTHCHECK --interval=60s --timeout=10s --start-period=30s \
      CMD python -c "
import redis.asyncio as redis, asyncio, os, sys
async def check():
    r = redis.from_url(os.environ['REDIS_URL'])
    v = await r.get(f'heartbeat:{os.environ[\"SERVICE_NAME\"]}')
    await r.aclose()
    sys.exit(0 if v else 1)
asyncio.run(check())"
  CMD: ["python", "main.py"]

═══════════════════════════════════════════════════════
TYPE: job — example-job
═══════════════════════════════════════════════════════

Runs once, exits. No server, no consumer.

── example-job/config.py ─────────────────────────────

Settings via pydantic-settings:
  SERVICE_NAME: str = "example-job"
  LOG_LEVEL: str = "INFO"
  LOG_FORMAT: str = "json"
  POSTGRES_DSN: str
  REDIS_URL: str

── example-job/main.py ───────────────────────────────

async def run():
  logger = get_logger(config.SERVICE_NAME)
  logger.info("Job started")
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

── example-job/steps/example_step.py ─────────────────

async def step_one(logger):
  logger.info("Step one started")
  await asyncio.sleep(1)  # TODO: implement — real logic goes here
  logger.info("Step one completed")

async def step_two(logger):
  logger.info("Step two started")
  await asyncio.sleep(1)  # TODO: implement — real logic goes here
  logger.info("Step two completed")

── example-job/Dockerfile ────────────────────────────

Stage 1 — builder: same pattern.
Stage 2 — runtime:
  No EXPOSE. No HEALTHCHECK.
  CMD: ["python", "main.py"]

═══════════════════════════════════════════════════════
DATABASE SCHEMA — infra/docker/postgres/init.sql
═══════════════════════════════════════════════════════

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE TABLE activity_log (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    timestamp    TIMESTAMPTZ NOT NULL DEFAULT now(),
    service      TEXT NOT NULL,
    action       TEXT NOT NULL,
    entity_type  TEXT,
    entity_id    UUID,
    status       TEXT NOT NULL CHECK (status IN ('started','success','failed','skipped')),
    payload      JSONB,
    result       JSONB,
    duration_ms  INTEGER,
    error        TEXT,
    request_id   TEXT,
    task_id      TEXT
);
CREATE INDEX idx_activity_log_timestamp ON activity_log (timestamp DESC);
CREATE INDEX idx_activity_log_service   ON activity_log (service);
CREATE INDEX idx_activity_log_status    ON activity_log (status);
CREATE INDEX idx_activity_log_entity    ON activity_log (entity_type, entity_id);

CREATE TABLE applications (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company         TEXT NOT NULL,
    role_title      TEXT NOT NULL,
    job_url         TEXT,
    job_description TEXT,
    status          TEXT NOT NULL DEFAULT 'discovered'
                    CHECK (status IN (
                        'discovered','researched','applied',
                        'followed_up','responded','closed'
                    )),
    cv_version      TEXT,
    connection_name TEXT,
    outreach_sent   BOOLEAN NOT NULL DEFAULT false,
    source          TEXT,
    applied_at      TIMESTAMPTZ,
    notes           TEXT,
    raw_data        JSONB,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$ BEGIN NEW.updated_at = now(); RETURN NEW; END; $$
LANGUAGE plpgsql;

CREATE TRIGGER applications_updated_at
BEFORE UPDATE ON applications
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

═══════════════════════════════════════════════════════
DOCKER COMPOSE
═══════════════════════════════════════════════════════

docker-compose.yml

rabbitmq:
  image: rabbitmq:3.13-management-alpine
  ports: ["5672:5672", "15672:15672"]
  environment:
    RABBITMQ_DEFAULT_USER: ${RABBITMQ_DEFAULT_USER}
    RABBITMQ_DEFAULT_PASS: ${RABBITMQ_DEFAULT_PASS}
    RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS: >-
      -rabbitmq_management load_definitions "/etc/rabbitmq/definitions.json"
  volumes:
    - rabbitmq_data:/var/lib/rabbitmq
    - ./infra/docker/rabbitmq/definitions.json:/etc/rabbitmq/definitions.json:ro
  healthcheck:
    test: rabbitmq-diagnostics ping --timeout 10
    interval: 15s
    timeout: 10s
    retries: 5
    start_period: 30s
  restart: unless-stopped

redis:
  image: redis:7-alpine
  command: redis-server --appendonly yes
  ports: ["6379:6379"]
  volumes: [redis_data:/data]
  healthcheck:
    test: redis-cli ping
    interval: 10s
    timeout: 5s
    retries: 5
  restart: unless-stopped

postgres:
  image: postgres:16-alpine
  environment:
    POSTGRES_DB: ${POSTGRES_DB}
    POSTGRES_USER: ${POSTGRES_USER}
    POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
  ports: ["5432:5432"]
  volumes:
    - postgres_data:/var/lib/postgresql/data
    - ./infra/docker/postgres/init.sql:/docker-entrypoint-initdb.d/init.sql
  healthcheck:
    test: pg_isready -U ${POSTGRES_USER}
    interval: 10s
    timeout: 5s
    retries: 5
  restart: unless-stopped

loki:
  image: grafana/loki:3.0.0
  ports: ["3100:3100"]
  command: -config.file=/etc/loki/local-config.yaml
  restart: unless-stopped

alloy:
  image: grafana/alloy:latest
  volumes:
    - ./infra/monitoring/alloy/config.alloy:/etc/alloy/config.alloy
    - /var/run/docker.sock:/var/run/docker.sock:ro
    - /var/lib/docker/containers:/var/lib/docker/containers:ro
  depends_on: [loki]
  restart: unless-stopped

grafana:
  image: grafana/grafana:11.0.0
  ports: ["3001:3000"]
  environment:
    GF_SECURITY_ADMIN_PASSWORD: ${GF_SECURITY_ADMIN_PASSWORD}
  volumes:
    - grafana_data:/var/lib/grafana
    - ./infra/monitoring/grafana/provisioning:/etc/grafana/provisioning
  depends_on: [loki]
  restart: unless-stopped

api-gateway:
  build: ./services/api-gateway
  ports: ["8000:8000"]
  env_file: .env
  depends_on:
    rabbitmq: {condition: service_healthy}
    redis:    {condition: service_healthy}
    postgres: {condition: service_healthy}
  restart: unless-stopped

example-api-service:
  build: ./services/example-api-service
  env_file: .env
  depends_on:
    rabbitmq: {condition: service_healthy}
    redis:    {condition: service_healthy}
    postgres: {condition: service_healthy}
  restart: unless-stopped
  # No ports — reachable only via api-gateway on the internal network

example-worker:
  build: ./services/example-worker
  env_file: .env
  depends_on:
    rabbitmq: {condition: service_healthy}
    redis:    {condition: service_healthy}
    postgres: {condition: service_healthy}
  restart: unless-stopped
  # No ports — pure consumer

example-job:
  build: ./services/example-job
  env_file: .env
  profiles: ["jobs"]
  depends_on:
    postgres: {condition: service_healthy}
    redis:    {condition: service_healthy}
  # Runs on demand: docker compose --profile jobs run --rm example-job
  # In Kubernetes becomes a CronJob

networks:
  job_engine_net:
    driver: bridge

All services: networks: [job_engine_net]

Volumes: rabbitmq_data, redis_data, postgres_data, grafana_data

── docker-compose.dev.yml ────────────────────────────

Overrides for hot reload. Merge with:
docker compose -f docker-compose.yml -f docker-compose.dev.yml up

example-api-service:
  volumes:
    - ./services/example-api-service:/app
    - ./shared:/shared
  command: uvicorn main:app --host 0.0.0.0 --port ${PORT} --reload

example-worker:
  volumes:
    - ./services/example-worker:/app
    - ./shared:/shared
  command: >
    watchmedo auto-restart --patterns="*.py" --recursive -- python main.py

api-gateway:
  volumes:
    - ./services/api-gateway:/app
    - ./shared:/shared
  command: uvicorn main:app --host 0.0.0.0 --port 8000 --reload

═══════════════════════════════════════════════════════
MONITORING
═══════════════════════════════════════════════════════

── infra/monitoring/alloy/config.alloy ───────────────

Configure Grafana Alloy to:
  1. Discover all Docker containers via Docker socket.
  2. Collect stdout and stderr from every container.
  3. Parse each line as JSON.
  4. Extract labels from parsed JSON: level, service.
  5. Add Docker metadata labels: compose_service, container_name.
  6. Forward to Loki at http://loki:3100/loki/api/v1/push.

── infra/monitoring/grafana/provisioning/ ────────────

datasources/loki.yaml:
  Pre-configure Loki at http://loki:3100. Set as default datasource.

dashboards/job-engine.json:
  Pre-built dashboard with these panels:

  Row 1 — Volume and errors
    - Log lines per minute stacked by service (bar chart)
    - Error and critical log rate over time (time series)

  Row 2 — Problems
    - Last 50 log lines where level=ERROR or level=CRITICAL:
      timestamp, service, message (table, auto-refresh 30s)
    - Dead letter queue depth per queue: dead.example_tasks,
      dead.linkedin_tasks, dead.cv_tasks, dead.notification_tasks
      (stat panels — sourced from RabbitMQ management API at
      http://rabbitmq:15672/api/queues/%2F/{queue_name})
    - Worker heartbeat status: one stat per worker showing last heartbeat
      age in seconds, red if > 90s

  Row 3 — Activity
    - activity_log recent rows: timestamp, service, action, status,
      duration_ms (table — Postgres datasource)
    - Activity status breakdown: count per status value (bar chart)
    - Application funnel: count per applications.status value (bar chart)

  Row 4 — DLQ detail
    - Table panel: last 20 messages in any dead letter queue
      Sourced from RabbitMQ management API with columns:
      queue, routing_key, death reason, original_expiry, payload preview

═══════════════════════════════════════════════════════
.env.example
═══════════════════════════════════════════════════════

# Postgres
POSTGRES_DB=jobengine
POSTGRES_USER=jobengine
POSTGRES_PASSWORD=changeme
POSTGRES_DSN=postgresql://jobengine:changeme@postgres:5432/jobengine

# RabbitMQ
RABBITMQ_DEFAULT_USER=jobengine
RABBITMQ_DEFAULT_PASS=changeme
AMQP_URL=amqp://jobengine:changeme@rabbitmq:5672/

# Redis
REDIS_URL=redis://redis:6379/0

# Grafana
GF_SECURITY_ADMIN_PASSWORD=changeme

# Logging
LOG_LEVEL=INFO
LOG_FORMAT=json

# Ports
API_GATEWAY_PORT=8000

═══════════════════════════════════════════════════════
.gitignore
═══════════════════════════════════════════════════════

.env
*.pyc
__pycache__/
.venv/
*.egg-info/
dist/
.DS_Store
*.log
secrets/
linkedin_profile/
*.pem
*.key

═══════════════════════════════════════════════════════
MAKEFILE
═══════════════════════════════════════════════════════

make up                → docker compose up -d
make down              → docker compose down
make dev               → docker compose -f docker-compose.yml \
                         -f docker-compose.dev.yml up
make logs              → docker compose logs -f
make logs s=NAME       → docker compose logs -f NAME
make shell s=NAME      → docker compose exec NAME bash
make ps                → docker compose ps
make rebuild s=NAME    → docker compose build NAME && \
                         docker compose up -d NAME
make run-job j=NAME    → docker compose --profile jobs run --rm NAME

make dlq               → list all dead letter queues and their message counts
                         curl -s -u ${RABBITMQ_DEFAULT_USER}:${RABBITMQ_DEFAULT_PASS} \
                         http://localhost:15672/api/queues | \
                         python3 -c "
import sys,json
qs=[q for q in json.load(sys.stdin) if q['name'].startswith('dead.')]
[print(f\"{q['name']:40} {q.get('messages',0)} messages\") for q in qs]"

make dlq-inspect q=NAME → show last 10 messages in a dead letter queue
                          curl -s -u ${RABBITMQ_DEFAULT_USER}:${RABBITMQ_DEFAULT_PASS} \
                          -X POST http://localhost:15672/api/queues/%2F/NAME/get \
                          -H "Content-Type: application/json" \
                          -d '{"count":10,"ackmode":"peek","encoding":"auto"}'

make dlq-purge q=NAME  → purge all messages from a dead letter queue (destructive)
                         curl -s -u ${RABBITMQ_DEFAULT_USER}:${RABBITMQ_DEFAULT_PASS} \
                         -X DELETE http://localhost:15672/api/queues/%2F/NAME/contents

make heartbeats        → show all worker heartbeat timestamps from Redis
                         docker compose exec redis redis-cli --scan \
                         --pattern 'heartbeat:*' | \
                         xargs -I{} docker compose exec redis redis-cli get {}

═══════════════════════════════════════════════════════
CONVENTIONS.md — write this file completely
═══════════════════════════════════════════════════════

# Job Engine — Service Conventions

## Service types

Every service is exactly one of three types. Determine the type first.

| Type | HTTP? | Queue consumer? | Runs continuously? |
|------|-------|-----------------|-------------------|
| api-service | Yes (FastAPI) | Optional | Yes |
| worker | No | Yes | Yes |
| job | No | No | No — exits after run |

## Decision rule

  Does anything need to call this service over HTTP?
  ├── Yes → api-service
  └── No  → Does it consume a queue?
             ├── Yes → worker
             └── No  → job

## Dead letter queue policy

Every worker queue has a corresponding dead.* queue declared in
infra/docker/rabbitmq/definitions.json.

A message goes to the DLQ when:
  - retry_count >= max_retries (business logic failure, exhausted retries)
  - The message body cannot be parsed as TaskMessage (protocol error)
  - An unrecoverable exception occurs that is not a JobEngineError

Application code never publishes to a DLQ directly. It calls
nack(requeue=False) and RabbitMQ routes the message automatically via
the x-dead-letter-exchange queue argument.

DLQ messages are retained for 7 days (x-message-ttl=604800000).

To inspect DLQ messages: make dlq-inspect q=dead.{queue_name}
To replay a message: consume it from the DLQ and republish to the
  original exchange with the original routing key.
To add a DLQ for a new worker: add both the normal queue and the
  dead.{queue_name} queue to definitions.json before deploying.

## Rules all services must follow

1. Install shared/ as a local package. Import from it. Never copy code out.

2. All async I/O must use async libraries:
   - asyncpg not psycopg2
   - redis.asyncio not redis-py sync
   - aio_pika not pika
   - httpx (async) not requests
   - await asyncio.sleep() never time.sleep()

3. No secrets in source or compose files. All config via pydantic-settings.

4. Services communicate via RabbitMQ (async) or api-gateway (sync).
   Never hardcode another service's internal address.

5. Every action touching an external service writes to activity_log via
   asyncio.create_task(db.write_activity(...)). Never await it inline.

6. api-services: health via GET /health.
   workers: health via Redis heartbeat key "heartbeat:{SERVICE_NAME}".
   jobs: health via exit code.

7. Dockerfiles must be multi-stage. Non-root user in runtime stage.

## Adding a new api-service

  [ ] Copy services/example-api-service/, rename, update SERVICE_NAME
  [ ] Add to docker-compose.yml — no exposed port unless it is the gateway
  [ ] Add proxy route in api-gateway/routers/proxy.py
  [ ] Implement routers/, handlers/, models/
  [ ] Verify GET /health returns healthy before merging

## Adding a new worker

  [ ] Copy services/example-worker/, rename, update SERVICE_NAME and QUEUE_NAME
  [ ] Add normal queue AND dead.{queue_name} queue to definitions.json
  [ ] Add service to docker-compose.yml — no ports
  [ ] Implement handlers/ and TASK_HANDLERS in consumer.py
  [ ] Verify heartbeat key appears in Redis within 60s of startup
  [ ] Verify messages consumed and appear in activity_log
  [ ] Verify make dlq shows the new dead.{queue_name} queue at zero

## Adding a new job

  [ ] Copy services/example-job/, rename, update SERVICE_NAME
  [ ] Add to docker-compose.yml under profiles: ["jobs"]
  [ ] Add make run-job j=NAME target to Makefile
  [ ] Implement steps/
  [ ] Verify exit code 0 on success, non-zero on failure

═══════════════════════════════════════════════════════
DELIVERY INSTRUCTIONS
═══════════════════════════════════════════════════════

Implement every file in the structure above completely.

Do not write placeholder comments except inside handler and step function
bodies where real business logic will go. Mark those with:
  # TODO: implement — [brief description of what goes here]

Do not add authentication. Added later as api-gateway middleware.
Do not add business logic. Handlers and steps simulate with asyncio.sleep().

After generating all files, output:

1. ASCII directory tree with checkmark next to every file created.

2. "First run" section with exact commands to:
   a. Copy .env.example to .env
   b. Start the full stack
   c. Verify RabbitMQ topology loaded (all queues including dead.* visible
      in management UI at http://localhost:15672)
   d. Verify worker heartbeat in Redis
   e. Verify logs appear in Grafana Loki at http://localhost:3001

3. "Adding linkedin-worker" worked example following the worker checklist,
   showing the exact definitions.json additions needed for linkedin_tasks
   and dead.linkedin_tasks queues.