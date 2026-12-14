"""HTTP API: `uvicorn jobsense.api:app`."""

from collections.abc import Iterator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from jobsense.db import make_engine
from jobsense.embeddings import Embedder, get_embedder
from jobsense.llm import GeminiClient, LLMError, get_llm
from jobsense.match import (
    RERANK_DEPTH,
    Match,
    Profile,
    RerankItem,
    extract_profile,
    profile_summary,
    rank_jobs,
    rerank,
)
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


def get_llm_client() -> GeminiClient:
    try:
        return get_llm()
    except LLMError as error:
        raise HTTPException(503, str(error)) from error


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


class MatchRequest(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=20000)]
    rerank: bool = True
    remote: bool | None = None
    location: str | None = Field(default=None, max_length=100)
    limit: int = Field(default=10, ge=1, le=RERANK_DEPTH)


class MatchResponse(BaseModel):
    profile: Profile
    reranked: bool
    rerank_error: str | None
    results: list[Match]


@app.post("/match")
def match_endpoint(
    request: MatchRequest,
    session: Annotated[Session, Depends(get_session)],
    embedder_factory: Annotated[object, Depends(get_embedder_factory)],
    llm: Annotated[GeminiClient, Depends(get_llm_client)],
) -> MatchResponse:
    """The pasted text is sent to Gemini and is neither stored nor logged here."""
    try:
        profile = extract_profile(llm, request.text)
    except LLMError as error:
        raise HTTPException(502, f"profile extraction failed: {error}") from error
    ranked = rank_jobs(
        session,
        profile,
        embedder_factory(),
        Filters(remote=request.remote, location=request.location),
        RERANK_DEPTH,
    )
    matches = [match for match, _ in ranked]
    reranked, rerank_error = False, None
    if request.rerank and ranked:
        items = [
            RerankItem(m.id, m.title, m.company, m.location, m.remote, description)
            for m, description in ranked
        ]
        try:
            judgements = rerank(llm, profile_summary(profile), items)
        except LLMError as error:
            rerank_error = str(error)  # the unreranked ranking is still useful
        else:
            by_id = {m.id: m for m in matches}
            matches = [
                by_id[j.job_id].model_copy(update={"why": j.why, "fit": j.fit}) for j in judgements
            ]
            reranked = True
    return MatchResponse(
        profile=profile,
        reranked=reranked,
        rerank_error=rerank_error,
        results=matches[: request.limit],
    )
