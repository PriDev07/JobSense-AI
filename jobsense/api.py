"""HTTP API: `uvicorn jobsense.api:app`."""

from collections.abc import Iterator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, FastAPI, Query
from pydantic import BaseModel, StringConstraints
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from jobsense.db import make_engine
from jobsense.embeddings import Embedder, get_embedder
from jobsense.search import Filters, Mode, Result, search

app = FastAPI(title="JobSense")


@lru_cache
def cached_engine() -> Engine:
    return make_engine()


@lru_cache
def cached_embedder() -> Embedder:
    return get_embedder()


def get_session() -> Iterator[Session]:
    with Session(cached_engine()) as session:
        yield session


def get_embedder_factory():
    """A factory, so that keyword search never loads the model."""
    return cached_embedder


class SearchResponse(BaseModel):
    query: str
    mode: Mode
    count: int
    results: list[Result]


@app.get("/search")
def search_endpoint(
    q: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)],
    session: Annotated[Session, Depends(get_session)],
    embedder_factory: Annotated[object, Depends(get_embedder_factory)],
    mode: Mode = Mode.hybrid,
    remote: bool | None = None,
    location: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
) -> SearchResponse:
    results = search(
        session,
        q,
        mode,
        Filters(remote=remote, location=location),
        limit,
        None if mode is Mode.keyword else embedder_factory(),
    )
    return SearchResponse(query=q, mode=mode, count=len(results), results=results)
