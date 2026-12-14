# JobSense

Hybrid job search and matching engine with an LLM agent layer and an evaluation harness.

Work in progress. Phases 1 (data and schema) and 2 (search) are done.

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

## Search

```bash
uv run uvicorn jobsense.api:app
```

```bash
curl "http://127.0.0.1:8000/search?q=python+backend&mode=hybrid&remote=true&limit=5"
```

`mode` is `keyword`, `semantic` or `hybrid` (default). `remote` and `location` (substring) filter in
SQL. Every result carries its rank and score from each list that found it. Interactive docs are at
`/docs`.

- **keyword:** Postgres full-text search. Jobs matching every term rank above partial matches.
- **semantic:** cosine distance over pgvector. Unfiltered queries use the HNSW index; filtered
  ones scan exactly so a selective filter cannot cut results short.
- **hybrid:** reciprocal rank fusion (k=60) of the top 100 from each.

Embeddings default to a local `bge-small-en-v1.5`. A Gemini option is described in
`.env.example`; it is covered by mocked tests only and has not been run against the live API.

## Test

```bash
uv run pytest && uv run ruff check .
```

Job data comes from [Remotive](https://remotive.com), [Arbeitnow](https://www.arbeitnow.com) and
public Greenhouse job boards. Each result keeps a link to the original posting.
