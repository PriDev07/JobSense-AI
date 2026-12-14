"""Idempotent ingestion: `python -m jobsense.ingest --source remotive`.

Rows are keyed by (source, source_id). A content hash decides what changed; only
new or changed rows lose their embedding and get a fresh one. Jobs that leave
their feed are marked inactive, never deleted.
"""

import argparse
import hashlib
import json
import logging
from collections.abc import Iterable
from dataclasses import dataclass
from typing import TypeVar

from sqlalchemy import Engine, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from jobsense.db import make_engine
from jobsense.embeddings import Embedder, get_embedder, job_text
from jobsense.models import Company, IngestionRun, Job
from jobsense.sources import (
    SOURCES,
    Batch,
    FeedError,
    RawJob,
    greenhouse_boards,
    make_client,
)

log = logging.getLogger(__name__)

CHUNK = 500
EMBED_CHUNK = 128

T = TypeVar("T")


@dataclass
class Stats:
    fetched: int = 0
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    deactivated: int = 0
    reactivated: int = 0
    embedded: int = 0


def content_hash(job: RawJob) -> str:
    """Hash of everything a user can see or search. Dates are left out on purpose."""
    fields = [
        job.title,
        job.company,
        job.description,
        job.url,
        job.location,
        job.remote,
        job.tags,
        job.salary,
    ]
    return hashlib.sha256(json.dumps(fields, ensure_ascii=False).encode()).hexdigest()


def _chunks(items: list[T], size: int) -> Iterable[list[T]]:
    for start in range(0, len(items), size):
        yield items[start : start + size]


def _company_ids(session: Session, names: set[str]) -> dict[str, int]:
    ids: dict[str, int] = {}
    for chunk in _chunks(sorted(names), CHUNK):
        session.execute(
            insert(Company).values([{"name": n} for n in chunk]).on_conflict_do_nothing()
        )
        rows = session.execute(select(Company.name, Company.id).where(Company.name.in_(chunk)))
        ids.update({name: company_id for name, company_id in rows})
    return ids


def apply_batch(
    session: Session, source: str, batch: Batch, stats: Stats, limit: int | None = None
) -> None:
    """Upsert one complete feed snapshot and deactivate what is no longer in it.

    `limit` caps the jobs kept per feed. Jobs already stored keep being updated;
    new ones only fill the remaining room. Deactivation always looks at the whole
    snapshot, so the cap never marks a live job as gone.
    """
    jobs = {job.source_id: job for job in batch.jobs}  # pagination can repeat items
    stats.fetched += len(jobs)

    existing = {
        row.source_id: row
        for row in session.execute(
            select(Job.id, Job.source_id, Job.content_hash, Job.is_active).where(
                Job.source == source, Job.scope == batch.scope
            )
        )
    }

    selected = jobs
    if limit is not None:
        selected = {sid: job for sid, job in jobs.items() if sid in existing}
        room = max(limit - len(selected), 0)
        selected |= dict([(sid, job) for sid, job in jobs.items() if sid not in existing][:room])

    new_or_changed: list[tuple[RawJob, str]] = []
    unchanged_ids: list[int] = []
    for source_id, job in selected.items():
        digest = content_hash(job)
        row = existing.get(source_id)
        if row is not None and not row.is_active:
            stats.reactivated += 1
        if row is None:
            stats.inserted += 1
            new_or_changed.append((job, digest))
        elif row.content_hash != digest:
            stats.updated += 1
            new_or_changed.append((job, digest))
        else:
            stats.unchanged += 1
            unchanged_ids.append(row.id)

    company_ids = _company_ids(session, {job.company for job, _ in new_or_changed})
    for chunk in _chunks(new_or_changed, CHUNK):
        values = [
            {
                "source": source,
                "source_id": job.source_id,
                "scope": batch.scope,
                "company_id": company_ids[job.company],
                "title": job.title,
                "description": job.description,
                "url": job.url,
                "location": job.location,
                "remote": job.remote,
                "tags": job.tags,
                "salary": job.salary,
                "posted_at": job.posted_at,
                "content_hash": digest,
            }
            for job, digest in chunk
        ]
        statement = insert(Job).values(values)
        replaced = [name for name in values[0] if name not in ("source", "source_id")]
        session.execute(
            statement.on_conflict_do_update(
                constraint="uq_jobs_source_source_id",
                set_={name: statement.excluded[name] for name in replaced}
                | {
                    "is_active": True,
                    "embedding": None,
                    "embedding_model": None,
                    "last_seen_at": func.now(),
                    "updated_at": func.now(),
                },
            )
        )

    for chunk in _chunks(unchanged_ids, CHUNK):
        session.execute(
            update(Job).where(Job.id.in_(chunk)).values(is_active=True, last_seen_at=func.now())
        )

    # An empty feed is far more likely to be an outage than every job closing at once.
    if not jobs:
        log.warning("%s/%s returned no jobs; not deactivating", source, batch.scope)
        return
    gone = [
        row.id for source_id, row in existing.items() if row.is_active and source_id not in jobs
    ]
    for chunk in _chunks(gone, CHUNK):
        session.execute(
            update(Job).where(Job.id.in_(chunk)).values(is_active=False, updated_at=func.now())
        )
    stats.deactivated += len(gone)


def embed_pending(engine: Engine, embedder: Embedder) -> int:
    """Embed active jobs that have no vector from the current model.

    Commits chunk by chunk, so an interrupted run resumes where it stopped.
    """
    total = 0
    while True:
        with Session(engine) as session, session.begin():
            rows = session.execute(
                select(Job, Company.name)
                .join(Company, Company.id == Job.company_id)
                .where(
                    Job.is_active,
                    or_(Job.embedding.is_(None), Job.embedding_model != embedder.model_name),
                )
                .order_by(Job.id)
                .limit(EMBED_CHUNK)
            ).all()
            if not rows:
                return total
            vectors = embedder.embed_documents(
                [job_text(j.title, name, j.location, j.tags, j.description) for j, name in rows]
            )
            for (job, _), vector in zip(rows, vectors, strict=True):
                job.embedding = vector
                job.embedding_model = embedder.model_name
        total += len(rows)
        log.info("embedded %d jobs", total)


def ingest(
    engine: Engine,
    source: str,
    feed: Iterable[Batch | FeedError],
    embedder: Embedder | None,
    limit: int | None = None,
) -> IngestionRun:
    """Run one ingestion and record it in ingestion_runs.

    Each batch commits on its own, so one bad feed does not undo the others.
    """
    with Session(engine, expire_on_commit=False) as session:
        run = IngestionRun(source=source)
        session.add(run)
        session.commit()

    stats = Stats()
    errors: list[str] = []
    status = "success"
    try:
        for item in feed:
            if isinstance(item, FeedError):
                errors.append(f"{item.scope}: {item.message}")
                continue
            with Session(engine) as session, session.begin():
                # Serialises concurrent runs of the same source.
                session.execute(select(func.pg_advisory_xact_lock(func.hashtext(source))))
                apply_batch(session, source, item, stats, limit)
        if embedder is not None:
            stats.embedded = embed_pending(engine, embedder)
        if errors:
            status = "partial"
    except Exception as error:
        status = "failed"
        errors.append(repr(error))
        raise
    finally:
        with Session(engine, expire_on_commit=False) as session:
            run = session.merge(run)
            for name, value in vars(stats).items():
                setattr(run, name, value)
            run.status = status
            run.error = "; ".join(errors)[:2000] or None
            run.finished_at = func.now()
            session.commit()
            session.refresh(run)
    return run


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m jobsense.ingest")
    parser.add_argument("--source", required=True, choices=[*SOURCES, "all"])
    parser.add_argument("--no-embed", action="store_true", help="skip the embedding step")
    parser.add_argument(
        "--limit", type=int, help="keep about this many jobs per source (default: everything)"
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    engine = make_engine()
    embedder = None if args.no_embed else get_embedder()
    failed = False
    with make_client() as client:
        for source in SOURCES if args.source == "all" else [args.source]:
            try:
                limit = args.limit
                if limit is not None and source == "greenhouse":
                    limit = max(limit // len(greenhouse_boards()), 1)  # spread over boards
                run = ingest(engine, source, SOURCES[source](client), embedder, limit)
            except Exception:
                log.exception("%s: ingestion failed", source)
                failed = True
                continue
            log.info(
                "%s: %s fetched=%d inserted=%d updated=%d unchanged=%d "
                "deactivated=%d reactivated=%d embedded=%d",
                source,
                run.status,
                run.fetched,
                run.inserted,
                run.updated,
                run.unchanged,
                run.deactivated,
                run.reactivated,
                run.embedded,
            )
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
