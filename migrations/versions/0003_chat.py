"""chat history, user preferences and a tool call log

Revision ID: 0003
Revises: 0002
"""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE chat_messages (
            id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            session_id text NOT NULL,
            turn       integer NOT NULL,
            content    jsonb NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    # History is always read as "the latest turns of one session".
    op.execute("CREATE INDEX ix_chat_messages_session_turn ON chat_messages (session_id, turn)")

    # The primary key is the upsert target and serves the per-session lookup.
    op.execute("""
        CREATE TABLE preferences (
            session_id text NOT NULL,
            key        text NOT NULL,
            value      text NOT NULL,
            updated_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (session_id, key)
        )
    """)

    op.execute("""
        CREATE TABLE tool_calls (
            id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            session_id text NOT NULL,
            name       text NOT NULL,
            args       jsonb NOT NULL,
            error      jsonb,
            created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_tool_calls_session ON tool_calls (session_id, id)")


def downgrade() -> None:
    op.execute("DROP TABLE tool_calls")
    op.execute("DROP TABLE preferences")
    op.execute("DROP TABLE chat_messages")
