"""`python -m jobsense.eval`: score every search mode against eval/qrels.csv."""

import json
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobsense.config import get_settings
from jobsense.db import make_engine
from jobsense.embeddings import Embedder, get_embedder
from jobsense.eval import files
from jobsense.eval.metrics import ndcg_at_k, recall_at_k, reciprocal_rank
from jobsense.models import Job
from jobsense.search import Filters, Mode, search

K = 10
METRICS = {f"recall@{K}": recall_at_k, f"nDCG@{K}": ndcg_at_k, f"MRR@{K}": reciprocal_rank}


@dataclass
class Report:
    # query_id -> mode -> metric -> value
    scores: dict[str, dict[Mode, dict[str, float]]] = field(default_factory=dict)
    relevant: dict[str, int] = field(default_factory=dict)
    no_relevant: list[str] = field(default_factory=list)
    unlabeled: list[str] = field(default_factory=list)
    unjudged: dict[Mode, int] = field(default_factory=lambda: dict.fromkeys(Mode, 0))


def evaluate(
    session: Session, queries: dict[str, str], labels: files.Labels, embedder: Embedder
) -> Report:
    report = Report()
    rows = session.execute(select(Job.id, Job.source, Job.source_id))
    keys = {row.id: files.job_key(row.source, row.source_id) for row in rows}
    for query_id, query in queries.items():
        grades = {key: grade for (qid, key), grade in labels.items() if qid == query_id}
        if not grades:
            report.unlabeled.append(query_id)
            continue
        if not any(grades.values()):
            # Recall and nDCG are undefined with nothing to find.
            report.no_relevant.append(query_id)
            continue
        report.relevant[query_id] = sum(grade > 0 for grade in grades.values())
        report.scores[query_id] = {}
        for mode in Mode:
            results = search(session, query, mode, Filters(), K, embedder)
            ranking = [keys[r.id] for r in results]
            report.unjudged[mode] += sum(key not in grades for key in ranking)
            report.scores[query_id][mode] = {
                name: metric(ranking, grades, K) for name, metric in METRICS.items()
            }
    return report


def mean(report: Report, mode: Mode, metric: str) -> float:
    return sum(s[mode][metric] for s in report.scores.values()) / len(report.scores)


def to_markdown(report: Report, queries: dict[str, str], context: str) -> str:
    lines = [
        "# Search evaluation",
        "",
        f"{context} Mean over {len(report.scores)} of {len(queries)} queries.",
        "",
        "| mode | " + " | ".join(METRICS) + " | unjudged in top 10 |",
        "|---" * (len(METRICS) + 2) + "|",
    ]
    for mode in Mode:
        values = " | ".join(f"{mean(report, mode, m):.3f}" for m in METRICS)
        lines.append(f"| {mode} | {values} | {report.unjudged[mode]} |")
    lines += [
        "",
        "Relevant means grade 1 or 2. Recall is against the pool of judged jobs, not the whole",
        "index, and cannot reach 1.0 for a query with more than 10 relevant jobs. nDCG uses",
        "gain 2^grade - 1. Unjudged jobs count as irrelevant.",
    ]
    if report.no_relevant:
        lines += ["", f"Excluded, no relevant job judged: {', '.join(report.no_relevant)}."]
    if report.unlabeled:
        lines += ["", f"Excluded, not labeled: {', '.join(report.unlabeled)}."]

    ndcg = f"nDCG@{K}"
    lines += [
        "",
        f"## Per query ({ndcg}, worst hybrid first)",
        "",
        "| id | query | relevant | " + " | ".join(Mode) + " |",
        "|---|---|---" + "|---" * len(Mode) + "|",
    ]
    for query_id in sorted(report.scores, key=lambda q: report.scores[q][Mode.hybrid][ndcg]):
        values = " | ".join(f"{report.scores[query_id][mode][ndcg]:.3f}" for mode in Mode)
        lines.append(
            f"| {query_id} | {queries[query_id]} | {report.relevant[query_id]} | {values} |"
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    labels = files.parse_labels(files.read_rows(files.QRELS))
    if not labels:
        raise SystemExit(
            f"No labels in {files.QRELS}. Fill in {files.SHEET}, then run "
            "`python -m jobsense.eval.label save`."
        )
    queries = files.load_queries()
    embedder = get_embedder()
    with Session(make_engine()) as session:
        fingerprint = files.corpus_fingerprint(session)
        report = evaluate(session, queries, labels, embedder)
    if not report.scores:
        raise SystemExit("No query has a relevant labeled job yet.")

    frozen = json.loads(files.CORPUS.read_text()) if files.CORPUS.exists() else {}
    if frozen.get("sha256") != fingerprint["sha256"]:
        print(
            "WARNING: the active jobs differ from the labeled set. Restore them with "
            "`python -m jobsense.eval.snapshot load`."
        )
    context = (
        f"{fingerprint['active_jobs']:,} active jobs (set `{fingerprint['sha256'][:12]}`), "
        f"embeddings `{get_settings().embedding_model}`."
    )
    markdown = to_markdown(report, queries, context)
    files.RESULTS.write_text(markdown)
    print(markdown)


if __name__ == "__main__":
    main()
