# Job Engine — Service Conventions

## Service types

Every service is exactly one of three types. Determine the type first.

| Type | HTTP? | Queue consumer? | Runs continuously? |
|------|-------|-----------------|-------------------|
| api-service | Yes (FastAPI) | Optional | Yes |
| worker | No | Yes | Yes |
| job | No | No | No — exits after run |

## Decision rule

```
Does anything need to call this service over HTTP?
├── Yes → api-service
└── No  → Does it consume a queue?
           ├── Yes → worker
           └── No  → job
```

## Dead letter queue policy

Every worker queue has a corresponding `dead.*` queue declared in
`infra/docker/rabbitmq/definitions.json`.

A message goes to the DLQ when:
- `retry_count >= max_retries` (business logic failure, exhausted retries)
- The message body cannot be parsed as `TaskMessage` (protocol error)
- An unrecoverable exception occurs that is not a `JobEngineError`

Application code never publishes to a DLQ directly. It calls
`nack(requeue=False)` and RabbitMQ routes the message automatically via
the `x-dead-letter-exchange` queue argument.

DLQ messages are retained for 7 days (`x-message-ttl=604800000`).

To inspect DLQ messages: `make dlq-inspect q=dead.{queue_name}`  
To replay a message: consume it from the DLQ and republish to the
  original exchange with the original routing key.  
To add a DLQ for a new worker: add both the normal queue and the
  `dead.{queue_name}` queue to `definitions.json` before deploying.

## Rules all services must follow

1. Install `shared/` as a local package. Import from it. Never copy code out.

2. All async I/O must use async libraries:
   - `asyncpg` not `psycopg2`
   - `redis.asyncio` not redis-py sync
   - `aio_pika` not `pika`
   - `httpx` (async) not `requests`
   - `await asyncio.sleep()` never `time.sleep()`

3. No secrets in source or compose files. All config via `pydantic-settings`.

4. Services communicate via RabbitMQ (async) or api-gateway (sync).
   Never hardcode another service's internal address.

5. Every action touching an external service writes to `activity_log` via
   `asyncio.create_task(db.write_activity(...))`. Never await it inline.

6. api-services: health via `GET /health`.  
   workers: health via Redis heartbeat key `heartbeat:{SERVICE_NAME}`.  
   jobs: health via exit code.

7. Dockerfiles must be multi-stage. Non-root user in runtime stage.

## Adding a new api-service

- [ ] Copy `services/example-api-service/`, rename, update `SERVICE_NAME`
- [ ] Add to `docker-compose.yml` — no exposed port unless it is the gateway
- [ ] Add proxy route in `api-gateway/routers/proxy.py`
- [ ] Implement `routers/`, `handlers/`, `models/`
- [ ] Verify `GET /health` returns healthy before merging

## Adding a new worker

- [ ] Copy `services/example-worker/`, rename, update `SERVICE_NAME` and `QUEUE_NAME`
- [ ] Add normal queue AND `dead.{queue_name}` queue to `definitions.json`
- [ ] Add service to `docker-compose.yml` — no ports
- [ ] Implement `handlers/` and `TASK_HANDLERS` in `consumer.py`
- [ ] Verify heartbeat key appears in Redis within 60s of startup
- [ ] Verify messages consumed and appear in `activity_log`
- [ ] Verify `make dlq` shows the new `dead.{queue_name}` queue at zero

## Adding a new job

- [ ] Copy `services/example-job/`, rename, update `SERVICE_NAME`
- [ ] Add to `docker-compose.yml` under `profiles: ["jobs"]`
- [ ] Add `make run-job j=NAME` target to Makefile
- [ ] Implement `steps/`
- [ ] Verify exit code 0 on success, non-zero on failure
