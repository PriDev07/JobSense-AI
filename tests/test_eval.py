import math

import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from jobsense.eval import files, label, snapshot
from jobsense.eval.__main__ import evaluate, to_markdown
from jobsense.eval.metrics import ndcg_at_k, recall_at_k, reciprocal_rank
from jobsense.ingest import ingest
from jobsense.models import Job
from jobsense.search import Mode
from jobsense.sources import Batch, RawJob

GRADES = {"a": 2, "b": 1, "c": 0, "d": 1}


def test_metrics_by_hand() -> None:
    ranking = ["c", "a", "x", "b"]

    assert recall_at_k(ranking, GRADES) == pytest.approx(2 / 3)
    assert reciprocal_rank(ranking, GRADES) == pytest.approx(1 / 2)
    dcg = 3 / math.log2(3) + 1 / math.log2(5)
    ideal = 3 + 1 / math.log2(3) + 1 / math.log2(4)
    assert ndcg_at_k(ranking, GRADES) == pytest.approx(dcg / ideal)


def test_metrics_respect_k_and_misses() -> None:
    assert recall_at_k(["x", "a"], GRADES, k=1) == 0
    assert reciprocal_rank(["x", "a"], GRADES, k=1) == 0
    assert ndcg_at_k(["a", "b", "d"], GRADES) == pytest.approx(1.0)


def raw(source_id: str, title: str) -> RawJob:
    return RawJob(
        source_id=source_id,
        title=title,
        company="Acme",
        description=f"=HYPERLINK() {title}",
        url=f"https://example.com/{source_id}",
    )


@pytest.fixture
def indexed(engine: Engine, embedder) -> Engine:
    jobs = [raw("1", "Python Engineer"), raw("2", "Chef")]
    ingest(engine, "demo", [Batch("", jobs)], embedder)
    return engine


def test_pool_is_deduplicated_and_keeps_labels(indexed: Engine, embedder) -> None:
    with Session(indexed) as session:
        rows = label.build_pool(session, {"q1": "python"}, embedder, {("q1", "demo/1"): 2})

    assert sorted(r["job_key"] for r in rows) == ["demo/1", "demo/2"]
    assert {r["job_key"]: r["relevance"] for r in rows} == {"demo/1": 2, "demo/2": ""}
    assert rows[0]["description"].startswith("'=HYPERLINK")


def test_labels_must_be_0_1_or_2() -> None:
    row = {"query_id": "q1", "job_key": "demo/1", "relevance": " 2 "}
    assert files.parse_labels([row, row | {"job_key": "k", "relevance": ""}]) == {
        ("q1", "demo/1"): 2
    }
    with pytest.raises(ValueError, match="row 2"):
        files.parse_labels([row | {"relevance": "yes"}])


def test_evaluate_skips_what_cannot_be_scored(indexed: Engine, embedder) -> None:
    queries = {"q1": "python", "q2": "chef", "q3": "unlabeled"}
    labels = {("q1", "demo/1"): 2, ("q2", "demo/1"): 0}
    with Session(indexed) as session:
        report = evaluate(session, queries, labels, embedder)

    assert list(report.scores) == ["q1"]
    assert (report.no_relevant, report.unlabeled) == (["q2"], ["q3"])
    assert report.scores["q1"][Mode.keyword]["recall@10"] == 1.0
    assert report.unjudged[Mode.semantic] == 1
    assert "| keyword | 1.000 |" in to_markdown(report, queries, "test")


def test_snapshot_restores_the_frozen_set(indexed: Engine, embedder, tmp_path) -> None:
    path = tmp_path / "snapshot.jsonl.gz"
    with Session(indexed) as session:
        before = files.corpus_fingerprint(session)
    assert snapshot.save(indexed, path) == 2

    # The feed moves on: one job closes and another appears.
    ingest(indexed, "demo", [Batch("", [raw("1", "Python Engineer"), raw("3", "New")])], embedder)
    snapshot.load(indexed, embedder, path)

    with Session(indexed) as session:
        assert files.corpus_fingerprint(session) == before
        assert session.scalar(select(func.count()).select_from(Job)) == 3
