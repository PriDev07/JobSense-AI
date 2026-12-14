"""The eval files: queries, relevance labels and the corpus fingerprint."""

import csv
import hashlib
import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobsense.models import Job

EVAL_DIR = Path("eval")
QUERIES = EVAL_DIR / "queries.jsonl"
SHEET = EVAL_DIR / "to_label.csv"  # not committed: contains posting text
# Extra rows needed to evaluate the reranker, which looks past the top 10.
RERANK_SHEET = EVAL_DIR / "to_label_rerank.csv"
QRELS = EVAL_DIR / "qrels.csv"
CORPUS = EVAL_DIR / "corpus.json"
RESULTS = EVAL_DIR / "results.md"
RESULTS_JSON = EVAL_DIR / "results.json"  # the same numbers, for the web app

GRADES = (0, 1, 2)
QREL_FIELDS = ["query_id", "job_key", "relevance", "title", "company", "url"]

Labels = dict[tuple[str, str], int]


def job_key(source: str, source_id: str) -> str:
    """Stable across database rebuilds, unlike jobs.id."""
    return f"{source}/{source_id}"


def load_queries(path: Path | None = None) -> dict[str, str]:
    lines = (path or QUERIES).read_text().splitlines()
    return {row["id"]: row["query"] for row in map(json.loads, filter(None, lines))}


def read_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    # utf-8-sig: spreadsheet apps often add a byte order mark.
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def write_rows(path: Path, fields: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def parse_labels(rows: list[dict[str, str]]) -> Labels:
    """Blank cells are unlabeled. Anything other than 0, 1 or 2 is an error."""
    labels: Labels = {}
    for line, row in enumerate(rows, start=2):
        value = (row.get("relevance") or "").strip()
        if not value:
            continue
        if value not in {str(g) for g in GRADES}:
            raise ValueError(f"row {line}: relevance must be 0, 1 or 2, got {value!r}")
        labels[row["query_id"], row["job_key"]] = int(value)
    return labels


def corpus_fingerprint(session: Session) -> dict:
    """Identifies the set of jobs that search can currently return."""
    rows = session.execute(
        select(Job.source, Job.source_id, Job.content_hash).where(Job.is_active)
    ).all()
    lines = sorted(f"{job_key(r.source, r.source_id)} {r.content_hash}" for r in rows)
    return {
        "active_jobs": len(lines),
        "sha256": hashlib.sha256("\n".join(lines).encode()).hexdigest(),
    }
