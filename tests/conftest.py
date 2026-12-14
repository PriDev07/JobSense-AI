"""A throwaway database per test session.

Uses TEST_DATABASE_URL if set (CI), otherwise starts a temporary Postgres with pgserver.
The target database is wiped, so never point it at real data.
"""

import hashlib
import os
import re
import shutil
import tempfile
from collections.abc import Iterator, Sequence

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, text

from jobsense import ratelimit
from jobsense.config import get_settings
from jobsense.db import make_engine


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        yield url
        return
    import pgserver

    directory = tempfile.mkdtemp(prefix="jobsense-pg-")
    server = pgserver.get_server(directory, cleanup_mode="stop")
    try:
        yield server.get_uri().replace("postgresql://", "postgresql+psycopg://", 1)
    finally:
        server.cleanup()
        shutil.rmtree(directory, ignore_errors=True)


@pytest.fixture(scope="session")
def migrated_engine(database_url: str) -> Iterator[Engine]:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    command.upgrade(config, "head")
    engine = make_engine(database_url)
    yield engine
    engine.dispose()


@pytest.fixture
def engine(migrated_engine: Engine) -> Engine:
    with migrated_engine.begin() as connection:
        connection.execute(
            text(
                "TRUNCATE jobs, companies, ingestion_runs, chat_messages, preferences, tool_calls "
                "RESTART IDENTITY CASCADE"
            )
        )
    return migrated_engine


class FakeEmbedder:
    """Bag-of-words vectors, so shared words mean higher similarity. Records documents."""

    model_name = "fake-model"

    def __init__(self) -> None:
        self.texts: list[str] = []

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        self.texts.extend(texts)
        return [self.embed_query(t) for t in texts]

    def embed_query(self, query: str) -> list[float]:
        dim = get_settings().embedding_dim
        vector = [0.0] * dim
        vector[0] = 0.01  # cosine distance is undefined for a zero vector
        for word in re.findall(r"\w+", query.lower()):
            vector[int(hashlib.sha256(word.encode()).hexdigest(), 16) % dim] += 1.0
        return vector


@pytest.fixture
def embedder() -> FakeEmbedder:
    return FakeEmbedder()


@pytest.fixture(autouse=True)
def fresh_rate_limit() -> None:
    ratelimit.reset()
