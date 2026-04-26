# job-engine

Personal job-application automation platform. Microservices communicating via RabbitMQ and HTTP, observable via Grafana/Loki.

## Quick start

```bash
cp .env.example .env
make up
```

Services:
- API Gateway: http://localhost:8000
- RabbitMQ Management: http://localhost:15672 (jobengine / changeme)
- Grafana: http://localhost:3001 (admin / changeme)

## Architecture

See [CONVENTIONS.md](CONVENTIONS.md) for service types, patterns, and how to add new services.

## Commands

```bash
make up               # start all services
make down             # stop all services
make dev              # start with hot reload
make logs             # tail all logs
make logs s=NAME      # tail one service
make shell s=NAME     # shell into a container
make ps               # service status
make rebuild s=NAME   # rebuild and restart one service
make run-job j=NAME   # run a job once
make dlq              # list dead letter queue depths
make dlq-inspect q=NAME  # peek at DLQ messages
make dlq-purge q=NAME    # purge a DLQ (destructive)
make heartbeats       # show worker heartbeat timestamps
```
