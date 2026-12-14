# JobSense

Hybrid job search and matching engine with an LLM agent layer and an evaluation harness.

Work in progress. Search works; the evaluation harness is built and waiting for hand labels, so there are no results yet.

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

## Match a resume

`POST /match` needs `GEMINI_API_KEY` in `.env` (free tier).

```bash
curl -X POST http://127.0.0.1:8000/match -H 'Content-Type: application/json' \
  -d '{"text": "CS student, Python and Postgres, wants a remote backend internship", "limit": 5}'
```

1. Gemini extracts skills, seniority, roles, locations and remote preference as schema-constrained
   JSON, validated by Pydantic with one retry.
2. Candidates are scored `0.6 * similarity + 0.4 * skill overlap`, plus 0.05 for a wanted location
   and minus 0.25 for a title at the wrong seniority. "Remote only" is a hard filter. These weights
   are hand-picked and have not been tuned or evaluated.
3. Unless `"rerank": false`, Gemini re-orders the top 20 and writes one sentence per job. It is told
   to use only the posting and the profile; nothing verifies that it did.

The pasted text is sent to Google, whose free tier may use it to improve its products, so leave out
contact details. JobSense does not store it.

## Chat

`POST /chat` is an agent with three tools: `search_jobs`, `get_job` and `save_preference`.

```bash
curl -X POST http://127.0.0.1:8000/chat -H 'Content-Type: application/json' \
  -d '{"session_id": "demo", "message": "I only want remote jobs. Find Python backend roles."}'
```

- Messages, preferences and every tool call are stored in Postgres. The model sees the last 10
  turns.
- Saved `remote_only` and `location` are applied to searches by the server, so they hold even if
  the model forgets. `seniority`, `role` and `skills` are only shown to the model.
- Tool arguments are validated with Pydantic; a bad call returns a structured error to the model.
- Posting text reaches the model, so the prompt marks it as untrusted. That is a mitigation, not a
  guarantee against prompt injection; the tools can only change the session's own preferences.
- There is no authentication: anyone who knows a `session_id` can continue the conversation.

`tests/test_agent.py` checks the plumbing with a scripted fake model. Whether the real model picks
the right tool is checked separately, and needs a key:

```bash
RUN_LIVE_TESTS=1 uv run pytest tests/test_agent_live.py
```

## Evaluate

30 queries in `eval/queries.jsonl`, scored by recall@10, nDCG@10 and MRR for each mode.

```bash
uv run python -m jobsense.eval.label export   # pool the top 10 of each mode into eval/to_label.csv
uv run python -m jobsense.eval.label save     # after labeling by hand: writes eval/qrels.csv
uv run python -m jobsense.eval                # writes eval/results.md
```

To measure the reranker too, label the extra candidates it can promote
(`python -m jobsense.eval.label extra`, then fill `eval/to_label_rerank.csv` and `save`) and run
`python -m jobsense.eval --rerank`. That scores the reranker with the search query standing in for a
profile, so it says nothing about the `/match` weights.

Labels are made by hand following `eval/LABELING.md`; nothing is auto-labeled. The sheet is shuffled
and does not say which mode found a job.

Feeds change daily, so the labeled job set is frozen with
`python -m jobsense.eval.snapshot save` and restored with `... load`. The snapshot holds other
people's posting text and is not committed, so a fresh clone can run the harness but cannot
reproduce these exact numbers.

## Test

```bash
uv run pytest && uv run ruff check .
```

Job data comes from [Remotive](https://remotive.com), [Arbeitnow](https://www.arbeitnow.com) and
public Greenhouse job boards. Each result keeps a link to the original posting.
