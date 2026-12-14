# JobSense

Job boards are searched by exact words, but people describe what they want loosely, and postings
open and close every day. JobSense keeps a changing index of real postings in Postgres and searches
it by keyword, by meaning, or both; ranks jobs against a pasted resume; and offers a chat agent
that remembers preferences. It also includes an evaluation harness, so that "which search is
better" can be answered with hand labels rather than impressions.

**Status:** everything below runs. The relevance labels are still being written, so **there are no
quality results yet**.

## Architecture

```mermaid
flowchart LR
    subgraph sources [Public job APIs]
        R[Remotive]
        A[Arbeitnow]
        G[Greenhouse boards]
    end
    sources --> I[Ingestion<br/>upsert, content hash,<br/>deactivate]
    I -->|new or changed rows| E[Embedder<br/>bge-small or Gemini]
    I --> DB[(Postgres 16<br/>pgvector + full text)]
    E --> DB

    UI[Next.js app] --> API[FastAPI]
    API --> S["/search: keyword, semantic, hybrid"]
    API --> M["/match: extract, rank, rerank"]
    API --> C["/chat: agent with 3 tools"]
    S --> DB
    M --> DB
    C --> DB
    M <--> L[Gemini]
    C <--> L
    H[Eval harness] --> S
    Q[(queries + hand labels)] --> H
```

## Setup

```bash
cp .env.example .env
```

```bash
docker compose up -d --build
```

```bash
docker compose run --rm api python -m jobsense.ingest --source all --limit 500
```

Open <http://localhost:3000> (API docs at <http://localhost:8000/docs>). Search needs no key. `/match` and chat need a
free `GEMINI_API_KEY` in `.env`; set it before the second command, or run that command again.

`--limit 500` keeps about 1,000 jobs, which embeds in a few minutes on a laptop. Drop it to ingest
everything. Ingestion is safe to re-run: unchanged jobs are not re-embedded, and jobs that left
their feed are marked inactive.

<details>
<summary>Running without Docker</summary>

Needs [uv](https://docs.astral.sh/uv/). `scripts/devdb.py` starts an embedded Postgres 16 with
pgvector; put the URL it prints into `.env` as `DATABASE_URL`.

```bash
uv run python scripts/devdb.py start
uv run alembic upgrade head
uv run python -m jobsense.ingest --source all --limit 500
uv run uvicorn jobsense.api:app
```

Then start the web app as described in [Web app](#web-app).

</details>

`make` wraps the common tasks (`ingest`, `migrate`, `serve`, `test`, `lint`, `eval`, `results`).
To run one inside Docker: `make ingest RUN="docker compose run --rm api"`.

## Web app

The frontend is a Next.js app in [`web/`](web/): search with shareable URLs, job detail, a
side-by-side comparison of the three modes, profile matching, chat, evaluation and an about page.
It needs Node 22 or newer and [pnpm](https://pnpm.io).

```bash
cd web && pnpm install && pnpm dev
```

`NEXT_PUBLIC_API_URL` (default `http://localhost:8000`) is the only setting it needs; see
`web/.env.example`. It holds no secrets. The API must list the app's address in `CORS_ORIGINS`.

| Command | What it does |
|---|---|
| `pnpm lint` / `pnpm typecheck` | ESLint, Prettier and TypeScript |
| `pnpm test` | Vitest component tests |
| `pnpm build && pnpm e2e` | Playwright tests against a mocked API (uses installed Chrome locally) |

Every API response is validated with Zod in `web/src/lib/api/`, the only code that calls the
backend. The Content Security Policy allows only the app itself and the configured API.

### Deploying the web app to Vercel

Not deployed or tried. Import the repository in Vercel, set the root directory to `web`, and set
`NEXT_PUBLIC_API_URL` to the public API address and `NEXT_PUBLIC_SITE_URL` to the Vercel address
(both are read at build time, so redeploy after changing them). Then add the Vercel address to the
API's `CORS_ORIGINS`. The API has to be hosted first; see [Deployment notes](#deployment-notes).

## How it works

### Index

- Rows are keyed by `(source, source_id)`. A content hash decides what changed; only new or changed
  rows are re-embedded.
- A job is deactivated only when its feed was read completely. A failed or empty feed leaves its
  jobs alone.
- Indexes (GIN, HNSW, btree) are explained in `migrations/versions/`.

### Search

`GET /search?q=python+backend&mode=hybrid&remote=true&location=berlin&limit=5`

- **keyword:** Postgres full-text search. Jobs matching every term rank above partial matches.
- **semantic:** cosine distance over pgvector. Unfiltered queries use the HNSW index; filtered ones
  scan exactly so a selective filter cannot cut results short.
- **hybrid:** reciprocal rank fusion (k=60) of the top 100 from each.

Every result carries its rank and score from each list that found it. A Gemini embedding option is
described in `.env.example`; it has mocked tests only and has not been run against the live API.

### Resume matching

`POST /match` with `{"text": "...", "rerank": true}`.

1. Gemini extracts skills, seniority, roles, locations and remote preference as schema-constrained
   JSON, validated by Pydantic with one retry.
2. Candidates are scored `0.6 * similarity + 0.4 * skill overlap`, plus 0.05 for a wanted location
   and minus 0.25 for a title at the wrong seniority. "Remote only" is a hard filter. These weights
   are hand-picked and have not been tuned or evaluated.
3. Optionally, Gemini re-orders the top 20 and writes one sentence per job. It is told to use only
   the posting and the profile; nothing verifies that it did.

The pasted text is sent to Google, whose free tier may use it to improve its products, so leave out
contact details. JobSense does not store it.

### Chat agent

`POST /chat` with `{"session_id": "...", "message": "..."}`, or `/chat/stream` for server-sent
events. Tools: `search_jobs`, `get_job`, `save_preference`. `GET /chat/{session_id}` returns the
history and `DELETE /chat/{session_id}/preferences/{key}` forgets a preference.

- Messages, preferences and every tool call are stored in Postgres. The model sees the last 10
  turns.
- Saved `remote_only` and `location` are applied to searches by the server, so they hold even if
  the model forgets. `seniority`, `role` and `skills` are only shown to the model.
- Tool arguments are validated with Pydantic; a bad call returns a structured error to the model.
- Posting text reaches the model, so the prompt marks it as untrusted. That is a mitigation, not a
  guarantee against prompt injection; the tools can only change the session's own preferences.

## Evaluation

30 queries in `eval/queries.jsonl`, scored by recall@10, nDCG@10 and MRR for each mode.

<!-- results:start -->
_No results yet: the relevance labels are not complete._
<!-- results:end -->

```bash
uv run python -m jobsense.eval.label export   # pool the top 10 of each mode into eval/to_label.csv
uv run python -m jobsense.eval.label save     # after labeling by hand: writes eval/qrels.csv
uv run python -m jobsense.eval                # writes eval/results.md
make results                                  # copies it into this section
```

Labels are made by hand following `eval/LABELING.md`; nothing is auto-labeled. The sheet is shuffled
and does not say which mode found a job.

To measure the reranker too, label the extra candidates it can promote
(`python -m jobsense.eval.label extra`, fill `eval/to_label_rerank.csv`, then `save`) and run
`python -m jobsense.eval --rerank`. That scores the reranker with the search query standing in for a
profile, so it says nothing about the `/match` weights.

Feeds change daily, so the labeled job set (1,002 active jobs) is frozen with
`python -m jobsense.eval.snapshot save` and restored with `... load`. The snapshot holds other
people's posting text and is not committed, so a fresh clone can run the harness but cannot
reproduce these exact numbers.

## Where it fails and why

Seen while trying queries by hand. These are examples, not measurements.

- **Seniority is mostly ignored by search.** "react frontend junior" returned a senior role first:
  one word barely moves an embedding, and keyword search treats it as optional.
- **Words are matched without meaning.** For "ml engineer llm startup", keyword search put a
  security engineer first because the posting contained every word, and hybrid results included a
  startup sales manager.
- **Matching without the reranker can put a non-internship first for an intern,** because only
  titles with words like "Senior" are penalised.
- **The agent can over-remember.** It first saved a one-off "Python backend" search as a lasting
  preference. A tighter prompt and a live test address that case; a prompt is not a guarantee.

Known from the design:

- **English only.** Some postings are in German; the embedding model and full-text configuration are
  both English.
- **The same role posted once per location** is stored as separate jobs and can crowd the results.
- **"Remote" is guessed for Greenhouse jobs** from the title and location text.
- **Location is a substring match,** so "Bangalore" does not find "Bengaluru".
- **Salary is rarely present** in these feeds, so it cannot be filtered on.
- **Arbeitnow only exposes recent postings,** so its jobs are deactivated as they age out even if
  the role is still open.

## Tests

```bash
uv run pytest && uv run ruff check .
```

Tests start their own temporary Postgres, or use `TEST_DATABASE_URL` (which gets wiped). They use a
fake embedder and a fake model, so they check the plumbing and not result quality. Whether the real
model picks the right tool is a separate, opt-in check that needs a key:

```bash
RUN_LIVE_TESTS=1 uv run pytest tests/test_agent_live.py
```

CI runs ruff, pytest and the web checks on every push, and builds the Docker setup and calls both
services. It has not run yet: the repository is not on GitHub.

## Deployment notes

Not deployed. The options below come from the providers' pages as of December 2026 and are untested.

- **Suggested:** a [Render](https://render.com/docs/free) free web service built from the
  `Dockerfile`, with a [Neon](https://neon.com/pricing) free Postgres, which includes pgvector. Set
  `DATABASE_URL` (with the `postgresql+psycopg://` prefix) and `GEMINI_API_KEY`, and run ingestion
  from your own machine against the Neon URL.
- **Expect limits:** the free web service sleeps when idle and has 512 MB of RAM, which is tight for
  the API with the embedding model loaded.
- **Not Render's free Postgres:** it expires 30 days after creation.
- **Before making it public:** chat has no authentication; anyone with a session id can read that
  conversation. `/match` and `/chat` are limited per client (`LLM_REQUESTS_PER_MINUTE`), which slows
  but does not stop someone using up the Gemini quota. Behind a host's proxy, set
  `FORWARDED_ALLOW_IPS` so that uvicorn sees real client addresses.

## What I'd do next

1. Finish labeling, then use the per-query table to pick what to fix.
2. Turn seniority into an extracted field on each job and filter on it.
3. Collapse the same role across locations.
4. Try a multilingual embedding model and measure it against the labels.
5. Tune the ranking weights on queries held out from the reported ones.
6. Schedule ingestion and add authentication.

## Data sources

[Remotive](https://remotive.com), [Arbeitnow](https://www.arbeitnow.com) and public Greenhouse job
boards. Every result links to the original posting. Check each source's terms before commercial use.
