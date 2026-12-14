"""companies, jobs, ingestion_runs and search indexes

Revision ID: 0001
Revises:
"""

from alembic import op

from jobsense.config import get_settings

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    dim = int(get_settings().embedding_dim)
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # Generated columns only accept IMMUTABLE functions; array_to_string is merely
    # STABLE in general, but is immutable for text[] so this wrapper is safe.
    op.execute("""
        CREATE FUNCTION immutable_join(text[]) RETURNS text
        LANGUAGE sql IMMUTABLE PARALLEL SAFE
        AS $$ SELECT array_to_string($1, ' ') $$
    """)

    op.execute("""
        CREATE TABLE companies (
            id   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            name text NOT NULL UNIQUE
        )
    """)

    op.execute(f"""
        CREATE TABLE jobs (
            id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            source          text NOT NULL,
            source_id       text NOT NULL,
            scope           text NOT NULL DEFAULT '',
            company_id      bigint NOT NULL REFERENCES companies (id),
            title           text NOT NULL,
            description     text NOT NULL,
            url             text NOT NULL,
            location        text NOT NULL,
            remote          boolean NOT NULL,
            tags            text[] NOT NULL,
            salary          text,
            posted_at       timestamptz,
            content_hash    text NOT NULL,
            is_active       boolean NOT NULL DEFAULT true,
            embedding       vector({dim}),
            embedding_model text,
            search_tsv      tsvector GENERATED ALWAYS AS (
                setweight(to_tsvector('english', title), 'A') ||
                setweight(to_tsvector('english', immutable_join(tags)), 'B') ||
                setweight(to_tsvector('english', location), 'B') ||
                setweight(to_tsvector('english', description), 'C')
            ) STORED,
            first_seen_at   timestamptz NOT NULL DEFAULT now(),
            last_seen_at    timestamptz NOT NULL DEFAULT now(),
            updated_at      timestamptz NOT NULL DEFAULT now(),
            -- The upsert key. Its index also serves per-source lookups during ingestion.
            CONSTRAINT uq_jobs_source_source_id UNIQUE (source, source_id)
        )
    """)

    op.execute("""
        CREATE TABLE ingestion_runs (
            id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            source      text NOT NULL,
            started_at  timestamptz NOT NULL DEFAULT now(),
            finished_at timestamptz,
            status      text NOT NULL DEFAULT 'running',
            fetched     integer NOT NULL DEFAULT 0,
            inserted    integer NOT NULL DEFAULT 0,
            updated     integer NOT NULL DEFAULT 0,
            unchanged   integer NOT NULL DEFAULT 0,
            deactivated integer NOT NULL DEFAULT 0,
            reactivated integer NOT NULL DEFAULT 0,
            embedded    integer NOT NULL DEFAULT 0,
            error       text
        )
    """)

    # GIN: an inverted index from lexeme to rows, which is what `search_tsv @@ query`
    # needs. GIN reads faster than GiST for text, at the cost of slower writes.
    op.execute("CREATE INDEX ix_jobs_search_tsv ON jobs USING gin (search_tsv)")

    # HNSW rather than ivfflat: ivfflat picks its cluster centroids from the rows
    # present at build time, so recall drifts as the index churns (and it is useless
    # if built on an empty table). HNSW is built incrementally and needs no training.
    # Cosine ops match the `<=>` operator used by semantic search.
    op.execute("CREATE INDEX ix_jobs_embedding ON jobs USING hnsw (embedding vector_cosine_ops)")

    # Btree for filters. Partial on is_active because searches never read dead rows.
    op.execute("CREATE INDEX ix_jobs_active_remote ON jobs (remote) WHERE is_active")
    op.execute("CREATE INDEX ix_jobs_active_posted_at ON jobs (posted_at DESC) WHERE is_active")
    # Foreign keys are not indexed automatically; used for company joins and filters.
    op.execute("CREATE INDEX ix_jobs_company_id ON jobs (company_id)")
    # No index on location: the filter is a substring match, which a btree cannot
    # serve, and a scan over ~10k rows is cheap. pg_trgm is the upgrade path.


def downgrade() -> None:
    op.execute("DROP TABLE ingestion_runs")
    op.execute("DROP TABLE jobs")
    op.execute("DROP TABLE companies")
    op.execute("DROP FUNCTION immutable_join(text[])")
