# Targets run on your machine by default. To run them in Docker:
#   make ingest RUN="docker compose run --rm api"
RUN ?= uv run
LIMIT ?= 500

.PHONY: up migrate ingest serve test lint eval results
up:
	docker compose up -d --build
migrate:
	$(RUN) alembic upgrade head
ingest:
	$(RUN) python -m jobsense.ingest --source all --limit $(LIMIT)
serve:
	$(RUN) uvicorn jobsense.api:app --reload
test:
	uv run pytest
lint:
	uv run ruff check . && uv run ruff format --check .
eval:
	$(RUN) python -m jobsense.eval
results:
	uv run python scripts/embed_results.py
