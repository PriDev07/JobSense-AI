"""Build the labeling sheet and save what was labeled in it.

    python -m jobsense.eval.label export   # writes eval/to_label.csv
    python -m jobsense.eval.label save     # copies your labels into eval/qrels.csv
    python -m jobsense.eval.label extra    # hybrid 11-20, only needed to score the reranker

The sheet pools the top 10 of every mode per query, in shuffled order and without
saying which mode found a job, so labels are not biased towards any of them.
"""

import argparse
import json
import random
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobsense.db import make_engine
from jobsense.embeddings import Embedder, get_embedder
from jobsense.eval import files
from jobsense.match import RERANK_DEPTH
from jobsense.models import Job
from jobsense.search import Filters, Mode, search

POOL_DEPTH = 10
DESCRIPTION_CHARS = 1500
SHEET_FIELDS = [
    "query_id",
    "query",
    "relevance",
    "title",
    "company",
    "location",
    "remote",
    "description",
    "url",
    "job_key",
]


def safe_cell(value: str) -> str:
    """Stop a spreadsheet from running posting text as a formula."""
    return f"'{value}" if value.startswith(("=", "+", "-", "@")) else value


def build_pool(
    session: Session,
    queries: dict[str, str],
    embedder: Embedder,
    labels: files.Labels,
    modes: tuple[Mode, ...] = tuple(Mode),
    depth: int = POOL_DEPTH,
) -> list[dict]:
    rows: list[dict] = []
    for query_id, query in queries.items():
        found = {
            result.id: result
            for mode in modes
            for result in search(session, query, mode, Filters(), depth, embedder)
        }
        details = {
            row.id: row
            for row in session.execute(
                select(Job.id, Job.source_id, Job.description).where(Job.id.in_(found))
            )
        }
        ids = sorted(found)
        random.Random(query_id).shuffle(ids)
        for job_id in ids:
            result, detail = found[job_id], details[job_id]
            key = files.job_key(result.source, detail.source_id)
            rows.append(
                {
                    "query_id": query_id,
                    "query": query,
                    "relevance": labels.get((query_id, key), ""),
                    "title": safe_cell(result.title),
                    "company": safe_cell(result.company),
                    "location": safe_cell(result.location),
                    "remote": "yes" if result.remote else "no",
                    "description": safe_cell(
                        " ".join(detail.description.split())[:DESCRIPTION_CHARS]
                    ),
                    "url": result.url,
                    "job_key": key,
                }
            )
    return rows


def existing_labels() -> files.Labels:
    """Saved labels, overridden by anything filled in on the current sheets."""
    labels: files.Labels = {}
    for path in (files.QRELS, files.SHEET, files.RERANK_SHEET):
        labels |= files.parse_labels(files.read_rows(path))
    return labels


def export() -> None:
    labels = existing_labels()
    with Session(make_engine()) as session:
        rows = build_pool(session, files.load_queries(), get_embedder(), labels)
        fingerprint = files.corpus_fingerprint(session)
    files.write_rows(files.SHEET, SHEET_FIELDS, rows)
    files.CORPUS.write_text(json.dumps(fingerprint | {"date": str(date.today())}, indent=2) + "\n")
    todo = sum(row["relevance"] == "" for row in rows)
    print(f"{files.SHEET}: {len(rows)} rows, {todo} to label")


def extra() -> None:
    """Write the reranker's candidates that are on neither the main sheet nor saved."""
    labels = existing_labels()
    done = {
        (r["query_id"], r["job_key"])
        for path in (files.SHEET, files.QRELS)
        for r in files.read_rows(path)
    }
    with Session(make_engine()) as session:
        rows = build_pool(
            session, files.load_queries(), get_embedder(), labels, (Mode.hybrid,), RERANK_DEPTH
        )
    rows = [r for r in rows if (r["query_id"], r["job_key"]) not in done]
    files.write_rows(files.RERANK_SHEET, SHEET_FIELDS, rows)
    print(f"{files.RERANK_SHEET}: {len(rows)} more rows for the reranker")


def save() -> None:
    sheet = files.read_rows(files.SHEET)
    if not sheet:
        raise SystemExit(f"{files.SHEET} is missing or empty; run export first")
    labels = existing_labels()
    sheet += files.read_rows(files.RERANK_SHEET)
    # Keep earlier judgements that are not on these sheets.
    rows = {(r["query_id"], r["job_key"]): r for r in files.read_rows(files.QRELS) + sheet}
    saved = [row | {"relevance": labels[key]} for key, row in sorted(rows.items()) if key in labels]
    files.write_rows(files.QRELS, files.QREL_FIELDS, saved)
    missing = sum((r["query_id"], r["job_key"]) not in labels for r in sheet)
    print(f"{files.QRELS}: {len(saved)} labels saved, {missing} sheet rows still blank")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m jobsense.eval.label")
    commands = {"export": export, "save": save, "extra": extra}
    parser.add_argument("command", choices=list(commands))
    commands[parser.parse_args().command]()


if __name__ == "__main__":
    main()
