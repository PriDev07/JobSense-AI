"""HTTP API: `uvicorn jobsense.api:app`."""

import json
import logging
from collections.abc import Iterator
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi import Path as PathParam
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from jobsense.agent import (
    Agent,
    ToolRecord,
    Turn,
    delete_preference,
    get_preferences,
    history,
)
from jobsense.config import get_settings
from jobsense.db import make_engine
from jobsense.embeddings import Embedder, get_embedder
from jobsense.eval import files as eval_files
from jobsense.jobs import JobDetail, SimilarJob, get_job, similar_jobs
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
from jobsense.ratelimit import llm_rate_limit
from jobsense.search import Filters, Mode, Result, Sort, search_page

app = FastAPI(title="JobSense")
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().allowed_origins,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
    expose_headers=["Retry-After"],
)

# uvicorn configures only its own loggers; this makes the tool call log visible.
logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s %(message)s")
logging.getLogger("jobsense").setLevel(logging.INFO)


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


def llm_http_error(context: str, error: LLMError) -> HTTPException:
    """Gemini's own rate limit is passed on as 429, so clients can say so."""
    if error.rate_limited:
        return HTTPException(429, f"{context}: {error}", headers={"Retry-After": "60"})
    return HTTPException(502, f"{context}: {error}")


PAGE = Path(__file__).parent / "static" / "index.html"


@app.get("/", include_in_schema=False)
def page() -> FileResponse:
    return FileResponse(PAGE)


class SearchResponse(BaseModel):
    query: str
    mode: Mode
    count: int
    offset: int
    has_more: bool
    results: list[Result]


class SimilarResponse(BaseModel):
    results: list[SimilarJob]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/search")
def search_endpoint(
    q: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)],
    session: Annotated[Session, Depends(get_session)],
    embedder_factory: Annotated[object, Depends(get_embedder_factory)],
    mode: Mode = Mode.hybrid,
    remote: bool | None = None,
    location: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
    offset: Annotated[int, Query(ge=0, le=200)] = 0,
    sort: Sort = Sort.relevance,
    posted_within_days: Annotated[int | None, Query(ge=1, le=365)] = None,
) -> SearchResponse:
    page = search_page(
        session,
        q,
        mode,
        Filters(remote=remote, location=location, posted_within_days=posted_within_days),
        limit,
        None if mode is Mode.keyword else embedder_factory(),
        offset=offset,
        sort=sort,
    )
    return SearchResponse(
        query=q,
        mode=mode,
        count=len(page.results),
        offset=offset,
        has_more=page.has_more,
        results=page.results,
    )


@app.get("/jobs/{job_id}")
def job_endpoint(job_id: int, session: Annotated[Session, Depends(get_session)]) -> JobDetail:
    job = get_job(session, job_id)
    if job is None:
        raise HTTPException(404, "no such job")
    return job


@app.get("/jobs/{job_id}/similar")
def similar_endpoint(
    job_id: int,
    session: Annotated[Session, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
) -> SimilarResponse:
    jobs = similar_jobs(session, job_id, limit)
    if jobs is None:
        raise HTTPException(404, "no such job")
    return SimilarResponse(results=jobs)


class MatchRequest(BaseModel):
    """Either pasted text, or a profile the user has already reviewed and edited."""

    text: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=20000)]
        | None
    ) = None
    profile: Profile | None = None
    rerank: bool = True
    remote: bool | None = None
    location: str | None = Field(default=None, max_length=100)
    limit: int = Field(default=10, ge=1, le=RERANK_DEPTH)

    @model_validator(mode="after")
    def one_input(self) -> "MatchRequest":
        if (self.text is None) == (self.profile is None):
            raise ValueError("send either 'text' or 'profile'")
        return self


class MatchResponse(BaseModel):
    profile: Profile
    reranked: bool
    rerank_error: str | None
    results: list[Match]


@app.post("/match", dependencies=[Depends(llm_rate_limit)])
def match_endpoint(
    request: MatchRequest,
    session: Annotated[Session, Depends(get_session)],
    embedder_factory: Annotated[object, Depends(get_embedder_factory)],
    llm: Annotated[GeminiClient, Depends(get_llm_client)],
) -> MatchResponse:
    """The pasted text is sent to Gemini and is neither stored nor logged here."""
    profile = request.profile
    if profile is None:
        try:
            profile = extract_profile(llm, request.text)
        except LLMError as error:
            raise llm_http_error("profile extraction failed", error) from error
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


SESSION_PATTERN = r"^[A-Za-z0-9_-]{1,64}$"
SessionId = Annotated[str, PathParam(pattern=SESSION_PATTERN)]


class ChatRequest(BaseModel):
    session_id: Annotated[str, StringConstraints(pattern=SESSION_PATTERN)]
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class ChatResponse(BaseModel):
    reply: str
    tool_calls: list[ToolRecord]
    jobs: list[Result]
    preferences: dict[str, str]


@app.post("/chat", dependencies=[Depends(llm_rate_limit)])
def chat_endpoint(
    request: ChatRequest,
    session: Annotated[Session, Depends(get_session)],
    embedder_factory: Annotated[object, Depends(get_embedder_factory)],
    llm: Annotated[GeminiClient, Depends(get_llm_client)],
) -> ChatResponse:
    """No authentication: anyone who knows a session_id can continue that conversation."""
    try:
        turn = Agent(session, llm, embedder_factory()).chat(request.session_id, request.message)
    except LLMError as error:
        raise llm_http_error("chat failed", error) from error
    return ChatResponse(
        **asdict(turn) | {"jobs": turn.jobs},
        preferences=get_preferences(session, request.session_id),
    )


@app.post("/chat/stream", dependencies=[Depends(llm_rate_limit)])
def chat_stream_endpoint(
    request: ChatRequest,
    session: Annotated[Session, Depends(get_session)],
    embedder_factory: Annotated[object, Depends(get_embedder_factory)],
    llm: Annotated[GeminiClient, Depends(get_llm_client)],
) -> StreamingResponse:
    """The same turn as /chat, sent as server-sent events while it happens."""
    agent = Agent(session, llm, embedder_factory())

    def events() -> Iterator[str]:
        try:
            for event in agent.events(request.session_id, request.message, Turn()):
                yield f"data: {json.dumps(event)}\n\n"
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
        except LLMError as error:
            # The 200 is already sent, so the failure travels as an event.
            status = 429 if error.rate_limited else 502
            failure = {"type": "error", "status": status, "message": str(error)}
            yield f"data: {json.dumps(failure)}\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/chat/{session_id}")
def chat_history_endpoint(
    session_id: SessionId, session: Annotated[Session, Depends(get_session)]
) -> dict:
    """No authentication: the session id is the only thing protecting a conversation."""
    return {
        "messages": history(session, session_id),
        "preferences": get_preferences(session, session_id),
    }


@app.delete("/chat/{session_id}/preferences/{key}")
def delete_preference_endpoint(
    session_id: SessionId, key: str, session: Annotated[Session, Depends(get_session)]
) -> dict[str, dict[str, str]]:
    delete_preference(session, session_id, key)
    return {"preferences": get_preferences(session, session_id)}


@app.get("/eval/results")
def eval_results_endpoint() -> dict:
    """What `python -m jobsense.eval` last wrote. No numbers are computed here."""
    if not eval_files.RESULTS_JSON.exists():
        return {"available": False}
    return json.loads(eval_files.RESULTS_JSON.read_text())
