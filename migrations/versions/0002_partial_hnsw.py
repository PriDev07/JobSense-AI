"""restrict the HNSW index to active jobs

Revision ID: 0002
Revises: 0001
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # An HNSW scan returns a fixed number of neighbours and filters afterwards, so
    # closed jobs left in the graph would crowd out live ones as the index churns.
    op.execute("DROP INDEX ix_jobs_embedding")
    op.execute(
        "CREATE INDEX ix_jobs_embedding ON jobs "
        "USING hnsw (embedding vector_cosine_ops) WHERE is_active"
    )


def downgrade() -> None:
    op.execute("DROP INDEX ix_jobs_embedding")
    op.execute("CREATE INDEX ix_jobs_embedding ON jobs USING hnsw (embedding vector_cosine_ops)")
