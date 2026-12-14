# JobSense

Hybrid job search and matching engine with an LLM agent layer and an evaluation harness.

Work in progress. Phase 1 (data and schema) is done.

## Run

With Docker:

```bash
cp .env.example .env
docker compose up -d postgres
uv run alembic upgrade head && uv run python -m jobsense.ingest --source all --limit 500
```

`--limit 500` keeps about 1,000 jobs in total, which embeds quickly on a laptop. Drop it to
ingest everything.

Without Docker, start an embedded Postgres 16 + pgvector instead and put the printed URL in
`.env` as `DATABASE_URL`:

```bash
uv run python scripts/devdb.py start
```

## Test

```bash
uv run pytest && uv run ruff check .
```

Job data comes from [Remotive](https://remotive.com), [Arbeitnow](https://www.arbeitnow.com) and
public Greenhouse job boards. Each result keeps a link to the original posting.
