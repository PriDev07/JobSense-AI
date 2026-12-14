"""Reading single jobs and their neighbours."""

from datetime import datetime

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from jobsense.models import Company, Job
from jobsense.search import Filters, semantic_search

# Fetched beyond the limit so that repeats of one role can be dropped.
SIMILAR_OVERFETCH = 20


class JobSummary(BaseModel):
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


class JobDetail(JobSummary):
    description: str
    is_active: bool


class SimilarJob(JobSummary):
    cosine_similarity: float


def summary_fields(job: Job, company: str) -> dict:
    return {
        "id": job.id,
        "title": job.title,
        "company": company,
        "location": job.location,
        "remote": job.remote,
        "salary": job.salary,
        "posted_at": job.posted_at,
        "source": job.source,
        "url": job.url,
        "tags": job.tags,
    }


def get_job(session: Session, job_id: int) -> JobDetail | None:
    """Closed jobs are returned too, so a shared link keeps working."""
    row = session.execute(
        select(Job, Company.name)
        .join(Company, Company.id == Job.company_id)
        .where(Job.id == job_id)
    ).first()
    if row is None:
        return None
    job, company = row
    return JobDetail(
        **summary_fields(job, company), description=job.description, is_active=job.is_active
    )


def similar_jobs(session: Session, job_id: int, limit: int) -> list[SimilarJob] | None:
    """Nearest open jobs by embedding, one per (title, company). None if no such job."""
    source = session.get(Job, job_id)
    if source is None:
        return None
    if source.embedding is None:
        return []
    scores = semantic_search(
        session,
        [float(value) for value in source.embedding],
        source.embedding_model,
        Filters(),
        limit + SIMILAR_OVERFETCH,
    )
    rows = session.execute(
        select(Job, Company.name)
        .join(Company, Company.id == Job.company_id)
        .where(Job.id.in_(scores))
    )
    jobs = {job.id: (job, company) for job, company in rows}
    seen = {(source.title, source.company_id)}
    found: list[SimilarJob] = []
    for other_id, score in scores.items():
        job, company = jobs[other_id]
        if other_id == job_id or (job.title, job.company_id) in seen:
            continue
        seen.add((job.title, job.company_id))
        found.append(
            SimilarJob(**summary_fields(job, company), cosine_similarity=score.cosine_similarity)
        )
    return found[:limit]
