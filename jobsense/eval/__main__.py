"""`python -m jobsense.eval`: score every search mode against eval/qrels.csv.

`--rerank` also scores hybrid search followed by the LLM reranker.
"""

import argparse
import json
from collections.abc import Callable
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobsense.config import get_settings
from jobsense.db import make_engine
from jobsense.embeddings import Embedder, get_embedder
from jobsense.eval import files
from jobsense.eval.metrics import ndcg_at_k, recall_at_k, reciprocal_rank
from jobsense.llm import GeminiClient, get_llm
from jobsense.match import RERANK_DEPTH, RerankItem, rerank
from jobsense.models import Job
from jobsense.search import Filters, Mode, Result, search

K = 10
RERANKED = "hybrid+rerank"
METRICS = {f"recall@{K}": recall_at_k, f"nDCG@{K}": ndcg_at_k, f"MRR@{K}": reciprocal_rank}


@dataclass
class Report:
    # query_id -> mode -> metric -> value
    scores: dict[str, dict[str, dict[str, float]]] = field(default_factory=dict)
    relevant: dict[str, int] = field(default_factory=dict)
    no_relevant: list[str] = field(default_factory=list)
    unlabeled: list[str] = field(default_factory=list)
    unjudged: dict[str, int] = field(default_factory=lambda: dict.fromkeys(Mode, 0))

    @property
    def modes(self) -> list[str]:
        return list(self.unjudged)


Reranker = Callable[[str, list[Result]], list[Result]]


def llm_reranker(session: Session, llm: GeminiClient) -> Reranker:
    """Rerank search results, using the query as the candidate description."""

    def run(query: str, results: list[Result]) -> list[Result]:
        ids = [r.id for r in results]
        rows = session.execute(select(Job.id, Job.description).where(Job.id.in_(ids)))
        descriptions = dict(rows.all())
        items = [
            RerankItem(r.id, r.title, r.company, r.location, r.remote, descriptions[r.id])
            for r in results
        ]
        by_id = {r.id: r for r in results}
        return [by_id[j.job_id] for j in rerank(llm, f"Searching for: {query}", items)]

    return run


def evaluate(
    session: Session,
    queries: dict[str, str],
    labels: files.Labels,
    embedder: Embedder,
    reranker: Reranker | None = None,
) -> Report:
    report = Report()
    if reranker:
        report.unjudged[RERANKED] = 0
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
        runs = {m: search(session, query, m, Filters(), K, embedder) for m in Mode}
        if reranker:
            pool = search(session, query, Mode.hybrid, Filters(), RERANK_DEPTH, embedder)
            runs[RERANKED] = reranker(query, pool)[:K] if pool else []
        for mode, results in runs.items():
            ranking = [keys[r.id] for r in results]
            report.unjudged[mode] += sum(key not in grades for key in ranking)
            report.scores[query_id][mode] = {
                name: metric(ranking, grades, K) for name, metric in METRICS.items()
            }
    return report


def mean(report: Report, mode: str, metric: str) -> float:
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
    for mode in report.modes:
        values = " | ".join(f"{mean(report, mode, m):.3f}" for m in METRICS)
        lines.append(f"| {mode} | {values} | {report.unjudged[mode]} |")
    lines += [
        "",
        "Relevant means grade 1 or 2. Recall is against the pool of judged jobs, not the whole",
        "index, and cannot reach 1.0 for a query with more than 10 relevant jobs. nDCG uses",
        "gain 2^grade - 1. Unjudged jobs count as irrelevant.",
    ]
    if any(report.unjudged.values()):
        lines += [
            "",
            "**Some results were never judged, so modes with more of them are understated.**",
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
        "| id | query | relevant | " + " | ".join(report.modes) + " |",
        "|---|---|---" + "|---" * len(report.modes) + "|",
    ]
    for query_id in sorted(report.scores, key=lambda q: report.scores[q][Mode.hybrid][ndcg]):
        values = " | ".join(f"{report.scores[query_id][mode][ndcg]:.3f}" for mode in report.modes)
        lines.append(
            f"| {query_id} | {queries[query_id]} | {report.relevant[query_id]} | {values} |"
        )
    return "\n".join(lines) + "\n"


def to_json(report: Report, queries: dict[str, str], details: dict) -> dict:
    """The same numbers as the Markdown report, for the web app."""
    recall, ndcg, mrr = METRICS
    return details | {
        "available": True,
        "queries_total": len(queries),
        "queries_evaluated": len(report.scores),
        "modes": [
            {
                "mode": mode,
                "recall": mean(report, mode, recall),
                "ndcg": mean(report, mode, ndcg),
                "mrr": mean(report, mode, mrr),
                "unjudged": report.unjudged[mode],
            }
            for mode in report.modes
        ],
        "per_query": [
            {
                "id": query_id,
                "query": queries[query_id],
                "relevant": report.relevant[query_id],
                "ndcg": {mode: scores[mode][ndcg] for mode in report.modes},
            }
            for query_id, scores in report.scores.items()
        ],
        "no_relevant": report.no_relevant,
        "unlabeled": report.unlabeled,
    }


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m jobsense.eval")
    parser.add_argument(
        "--rerank", action="store_true", help="also score the LLM reranker (needs GEMINI_API_KEY)"
    )
    args = parser.parse_args()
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
        llm = get_llm() if args.rerank else None
        reranker = llm_reranker(session, llm) if llm else None
        report = evaluate(session, queries, labels, embedder, reranker)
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
    if llm:
        context += f" Reranker `{llm.model}`, given the search query as the candidate."
    markdown = to_markdown(report, queries, context)
    files.RESULTS.write_text(markdown)
    details = {
        "active_jobs": fingerprint["active_jobs"],
        "embedding_model": get_settings().embedding_model,
        "reranker": llm.model if llm else None,
        "matches_labeled_set": frozen.get("sha256") == fingerprint["sha256"],
    }
    files.RESULTS_JSON.write_text(json.dumps(to_json(report, queries, details), indent=2) + "\n")
    print(markdown)


if __name__ == "__main__":
    main()
