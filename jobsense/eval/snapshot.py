"""Freeze the searchable jobs, so labels stay valid while the feeds move on.

    python -m jobsense.eval.snapshot save
    python -m jobsense.eval.snapshot load

The snapshot stays on disk under data/ and is not committed: it is other
people's posting text.
"""

import argparse
import gzip
import json
from dataclasses import asdict
from pathlib import Path

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from jobsense.db import make_engine
from jobsense.embeddings import Embedder, get_embedder
from jobsense.ingest import ingest
from jobsense.models import Company, Job
from jobsense.sources import Batch, RawJob, parse_iso

SNAPSHOT = Path("data/eval_snapshot.jsonl.gz")


def save(engine: Engine, path: Path = SNAPSHOT) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    with Session(engine) as session, gzip.open(path, "wt", encoding="utf-8") as handle:
        rows = session.execute(
            select(Job, Company.name)
            .join(Company, Company.id == Job.company_id)
            .where(Job.is_active)
            .order_by(Job.source, Job.scope, Job.source_id)
        ).all()
        for job, company in rows:
            raw = RawJob(
                source_id=job.source_id,
                title=job.title,
                company=company,
                description=job.description,
                url=job.url,
                location=job.location,
                remote=job.remote,
                tags=job.tags,
                salary=job.salary,
                posted_at=job.posted_at,
            )
            record = {"source": job.source, "scope": job.scope, **asdict(raw)}
            handle.write(json.dumps(record, default=str) + "\n")
    return len(rows)


def load(engine: Engine, embedder: Embedder | None, path: Path = SNAPSHOT) -> int:
    """Make the snapshot the active set again, using the normal ingestion path."""
    batches: dict[str, dict[str, list[RawJob]]] = {}
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            record = json.loads(line)
            source, scope = record.pop("source"), record.pop("scope")
            record["posted_at"] = parse_iso(record["posted_at"])
            batches.setdefault(source, {}).setdefault(scope, []).append(RawJob(**record))
    total = 0
    for source, scopes in batches.items():
        run = ingest(engine, source, [Batch(s, jobs) for s, jobs in scopes.items()], embedder)
        total += run.fetched
    return total


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m jobsense.eval.snapshot")
    parser.add_argument("command", choices=["save", "load"])
    command = parser.parse_args().command
    engine = make_engine()
    if command == "save":
        print(f"saved {save(engine)} jobs to {SNAPSHOT}")
    else:
        print(f"loaded {load(engine, get_embedder())} jobs from {SNAPSHOT}")


if __name__ == "__main__":
    main()
