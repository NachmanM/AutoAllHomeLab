.PHONY: up down dev logs shell ps rebuild run-job dlq dlq-inspect dlq-purge heartbeats

up:
	docker compose up -d

down:
	docker compose down

dev:
	docker compose -f docker-compose.yml -f docker-compose.dev.yml up

logs:
	docker compose logs -f $(s)

shell:
	docker compose exec $(s) bash

ps:
	docker compose ps

rebuild:
	docker compose build $(s) && docker compose up -d $(s)

run-job:
	docker compose --profile jobs run --rm $(j)

dlq:
	@curl -s -u $${RABBITMQ_DEFAULT_USER}:$${RABBITMQ_DEFAULT_PASS} \
	  http://localhost:15672/api/queues | \
	  python3 -c "\
import sys,json; \
qs=[q for q in json.load(sys.stdin) if q['name'].startswith('dead.')]; \
[print(f\"{q['name']:40} {q.get('messages',0)} messages\") for q in qs]"

dlq-inspect:
	@curl -s -u $${RABBITMQ_DEFAULT_USER}:$${RABBITMQ_DEFAULT_PASS} \
	  -X POST http://localhost:15672/api/queues/%2F/$(q)/get \
	  -H "Content-Type: application/json" \
	  -d '{"count":10,"ackmode":"peek","encoding":"auto"}'

dlq-purge:
	@curl -s -u $${RABBITMQ_DEFAULT_USER}:$${RABBITMQ_DEFAULT_PASS} \
	  -X DELETE http://localhost:15672/api/queues/%2F/$(q)/contents

heartbeats:
	@docker compose exec redis redis-cli --scan --pattern 'heartbeat:*' | \
	  xargs -I{} docker compose exec redis redis-cli get {}
