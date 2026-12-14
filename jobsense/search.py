"""Keyword, semantic and hybrid search over active jobs."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from pydantic import BaseModel
from sqlalchemy import ColumnElement, Text, case, cast, func, literal_column, select, text
from sqlalchemy.dialects.postgresql import TSQUERY
from sqlalchemy.orm import Session

from jobsense.embeddings import Embedder
from jobsense.models import Company, Job

RRF_K = 60
# How deep each list goes before fusion.
POOL = 100
# HNSW candidate list size; must be at least POOL or results are cut short.
EF_SEARCH = 200


class Mode(StrEnum):
    keyword = "keyword"
    semantic = "semantic"
    hybrid = "hybrid"


class Sort(StrEnum):
    relevance = "relevance"
    newest = "newest"


@dataclass(frozen=True)
class Filters:
    remote: bool | None = None
    location: str | None = None
    posted_within_days: int | None = None

    def conditions(self) -> list[ColumnElement[bool]]:
        conditions = [Job.is_active]
        if self.remote is not None:
            conditions.append(Job.remote.is_(self.remote))
        if self.location:
            # autoescape: a literal "%" or "_" from the user must not act as a wildcard.
            conditions.append(Job.location.icontains(self.location, autoescape=True))
        if self.posted_within_days is not None:
            cutoff = datetime.now(UTC) - timedelta(days=self.posted_within_days)
            conditions.append(Job.posted_at >= cutoff)
        return conditions

    @property
    def narrows(self) -> bool:
        return self.remote is not None or bool(self.location) or self.posted_within_days is not None


class KeywordScore(BaseModel):
    rank: int
    ts_rank_cd: float
    matched_all_terms: bool


class SemanticScore(BaseModel):
    rank: int
    cosine_similarity: float


class Scores(BaseModel):
    keyword: KeywordScore | None = None
    semantic: SemanticScore | None = None
    rrf: float | None = None


class Result(BaseModel):
    id: int
    title: str
    company: str
    location: str
    remote: bool
    salary: str | None
    posted_at: datetime | None
    source: str
    url: str
    tags: list[str]
    score: float
    scores: Scores


class Page(BaseModel):
    results: list[Result]
    has_more: bool


def keyword_search(
    session: Session, query: str, filters: Filters, limit: int
) -> dict[int, KeywordScore]:
    """Full-text search. Jobs containing every term rank above partial matches.

    Requiring every term alone would return nothing for most multi-word queries.
    """
    every_term = func.plainto_tsquery(literal_column("'english'"), query)
    any_term = cast(func.replace(cast(every_term, Text), "&", "|"), TSQUERY)
    matched_all = Job.search_tsv.op("@@")(every_term)
    rank = case(
        (matched_all, func.ts_rank_cd(Job.search_tsv, every_term)),
        else_=func.ts_rank_cd(Job.search_tsv, any_term),
    )
    rows = session.execute(
        select(Job.id, rank.label("rank"), matched_all.label("matched_all"))
        .where(Job.search_tsv.op("@@")(any_term), *filters.conditions())
        .order_by(matched_all.desc(), rank.desc(), Job.id)
        .limit(limit)
    )
    return {
        row.id: KeywordScore(rank=i, ts_rank_cd=row.rank, matched_all_terms=row.matched_all)
        for i, row in enumerate(rows, start=1)
    }


def semantic_search(
    session: Session,
    vector: list[float],
    model_name: str,
    filters: Filters,
    limit: int,
) -> dict[int, SemanticScore]:
    """Nearest neighbours by cosine distance.

    Unfiltered queries use the HNSW index. An HNSW scan applies filters after
    picking neighbours, so a selective filter can return too few rows (pgvector
    only fixes this from 0.8). Filtered queries therefore scan exactly, which is
    fast at this size: the "+ 0" stops the planner from using the index.
    """
    distance = Job.embedding.cosine_distance(vector)
    session.execute(text(f"SET LOCAL hnsw.ef_search = {EF_SEARCH}"))
    rows = session.execute(
        select(Job.id, distance.label("distance"))
        # Vectors from different models are not comparable.
        .where(Job.embedding_model == model_name, *filters.conditions())
        .order_by(distance + 0 if filters.narrows else distance)
        .limit(limit)
    )
    return {
        row.id: SemanticScore(rank=i, cosine_similarity=1 - row.distance)
        for i, row in enumerate(rows, start=1)
    }


def reciprocal_rank_fusion(rankings: list[list[int]], k: int = RRF_K) -> dict[int, float]:
    """Score each id by the sum of 1 / (k + rank) over the lists it appears in."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1 / (k + rank)
    return dict(sorted(scores.items(), key=lambda pair: (-pair[1], pair[0])))


def search_page(
    session: Session,
    query: str,
    mode: Mode,
    filters: Filters,
    limit: int,
    embedder: Embedder | None = None,
    offset: int = 0,
    sort: Sort = Sort.relevance,
) -> Page:
    """One page of results. `embedder` is required unless mode is keyword.

    Each list is POOL deep whatever the page, so paging never reshuffles results.
    Sorting by date orders those best matches, not the whole index.
    """
    depth = max(POOL, offset + limit + 1)
    keyword: dict[int, KeywordScore] = {}
    semantic: dict[int, SemanticScore] = {}
    if mode is not Mode.semantic:
        keyword = keyword_search(session, query, filters, depth)
    if mode is not Mode.keyword:
        if embedder is None:
            raise ValueError(f"{mode} search needs an embedder")
        vector = embedder.embed_query(query)
        semantic = semantic_search(session, vector, embedder.model_name, filters, depth)

    rrf: dict[int, float] = {}
    if mode is Mode.keyword:
        ranked = {i: s.ts_rank_cd for i, s in keyword.items()}
    elif mode is Mode.semantic:
        ranked = {i: s.cosine_similarity for i, s in semantic.items()}
    else:
        ranked = rrf = reciprocal_rank_fusion([list(keyword), list(semantic)])
    ordered = list(ranked)
    if sort is Sort.newest:
        dates = dict(
            session.execute(select(Job.id, Job.posted_at).where(Job.id.in_(ordered))).all()
        )
        oldest = datetime.min.replace(tzinfo=UTC)
        ordered.sort(key=lambda i: dates[i] or oldest, reverse=True)
    ids = ordered[offset : offset + limit]

    rows = session.execute(
        select(Job, Company.name).join(Company, Company.id == Job.company_id).where(Job.id.in_(ids))
    )
    jobs = {job.id: (job, company) for job, company in rows}
    results = []
    for job_id in ids:
        job, company = jobs[job_id]
        results.append(
            Result(
                id=job.id,
                title=job.title,
                company=company,
                location=job.location,
                remote=job.remote,
                salary=job.salary,
                posted_at=job.posted_at,
                source=job.source,
                url=job.url,
                tags=job.tags,
                score=ranked[job_id],
                scores=Scores(
                    keyword=keyword.get(job_id),
                    semantic=semantic.get(job_id),
                    rrf=rrf.get(job_id),
                ),
            )
        )
    return Page(results=results, has_more=len(ordered) > offset + limit)


def search(
    session: Session,
    query: str,
    mode: Mode,
    filters: Filters,
    limit: int,
    embedder: Embedder | None = None,
) -> list[Result]:
    """The top `limit` results."""
    return search_page(session, query, mode, filters, limit, embedder).results
