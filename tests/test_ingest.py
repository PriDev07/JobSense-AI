from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session

from jobsense.ingest import ingest
from jobsense.models import Company, IngestionRun, Job
from jobsense.sources import Batch, FeedError, RawJob


def raw(source_id: str, **overrides: object) -> RawJob:
    values: dict = {
        "source_id": source_id,
        "title": f"Backend Engineer {source_id}",
        "company": "Acme",
        "description": "Build Python services on Postgres.",
        "url": f"https://example.com/{source_id}",
        "tags": ["python"],
    }
    return RawJob(**(values | overrides))


def jobs_by_id(engine: Engine) -> dict[str, Job]:
    with Session(engine) as session:
        return {job.source_id: job for job in session.scalars(select(Job))}


def test_first_run_inserts_and_embeds(engine: Engine, embedder) -> None:
    run = ingest(engine, "demo", [Batch("", [raw("1"), raw("2")])], embedder)

    assert (run.status, run.fetched, run.inserted, run.embedded) == ("success", 2, 2, 2)
    assert all(job.embedding is not None for job in jobs_by_id(engine).values())
    with Session(engine) as session:
        assert len(session.scalars(select(Company)).all()) == 1


def test_rerun_is_idempotent(engine: Engine, embedder) -> None:
    feed = [Batch("", [raw("1"), raw("2")])]
    ingest(engine, "demo", feed, embedder)
    before = jobs_by_id(engine)

    run = ingest(engine, "demo", feed, embedder)

    assert (run.inserted, run.updated, run.unchanged, run.embedded) == (0, 0, 2, 0)
    after = jobs_by_id(engine)
    assert {k: v.id for k, v in after.items()} == {k: v.id for k, v in before.items()}
    assert len(embedder.texts) == 2


def test_only_changed_rows_are_reembedded(engine: Engine, embedder) -> None:
    ingest(engine, "demo", [Batch("", [raw("1"), raw("2")])], embedder)
    embedder.texts.clear()

    changed = raw("2", title="Staff Data Engineer")
    run = ingest(engine, "demo", [Batch("", [raw("1"), changed])], embedder)

    assert (run.updated, run.unchanged, run.embedded) == (1, 1, 1)
    assert len(embedder.texts) == 1 and "Staff Data Engineer" in embedder.texts[0]
    assert jobs_by_id(engine)["2"].title == "Staff Data Engineer"


def test_disappeared_job_is_deactivated_then_reactivated(engine: Engine, embedder) -> None:
    both = [Batch("", [raw("1"), raw("2")])]
    ingest(engine, "demo", both, embedder)

    run = ingest(engine, "demo", [Batch("", [raw("1")])], embedder)
    assert run.deactivated == 1
    assert not jobs_by_id(engine)["2"].is_active

    run = ingest(engine, "demo", both, embedder)
    assert (run.reactivated, run.embedded) == (1, 0)  # same content, vector still valid
    assert jobs_by_id(engine)["2"].is_active


def test_empty_feed_does_not_wipe_the_index(engine: Engine, embedder) -> None:
    ingest(engine, "demo", [Batch("", [raw("1")])], embedder)

    run = ingest(engine, "demo", [Batch("", [])], embedder)

    assert run.deactivated == 0
    assert jobs_by_id(engine)["1"].is_active


def test_failed_feed_leaves_its_jobs_alone(engine: Engine, embedder) -> None:
    ingest(engine, "demo", [Batch("a", [raw("a:1")]), Batch("b", [raw("b:1")])], embedder)

    run = ingest(engine, "demo", [Batch("a", [raw("a:2")]), FeedError("b", "HTTP 500")], embedder)

    assert run.status == "partial"
    assert run.error == "b: HTTP 500"
    jobs = jobs_by_id(engine)
    assert not jobs["a:1"].is_active
    assert jobs["b:1"].is_active


def test_crashing_feed_is_recorded(engine: Engine, embedder) -> None:
    def feed():
        raise RuntimeError("boom")
        yield

    try:
        ingest(engine, "demo", feed(), embedder)
    except RuntimeError:
        pass
    else:
        raise AssertionError("expected the error to propagate")

    with Session(engine) as session:
        run = session.scalars(select(IngestionRun)).one()
    assert run.status == "failed"
    assert "boom" in run.error


def test_search_vector_is_generated(engine: Engine, embedder) -> None:
    ingest(engine, "demo", [Batch("", [raw("1")])], embedder)

    with engine.connect() as connection:
        count = connection.scalar(
            text(
                "SELECT count(*) FROM jobs "
                "WHERE search_tsv @@ websearch_to_tsquery('english', 'python services')"
            )
        )
    assert count == 1


def test_limit_caps_new_jobs_without_deactivating_live_ones(engine: Engine, embedder) -> None:
    ingest(engine, "demo", [Batch("", [raw("1"), raw("2")])], embedder, limit=2)

    # "3" is newer and listed first; there is no room for it while 1 and 2 are live.
    run = ingest(engine, "demo", [Batch("", [raw("3"), raw("1"), raw("2")])], embedder, limit=2)
    assert (run.inserted, run.unchanged, run.deactivated) == (0, 2, 0)

    # Once "1" leaves the feed, its slot goes to "3".
    run = ingest(engine, "demo", [Batch("", [raw("3"), raw("2")])], embedder, limit=2)
    assert (run.inserted, run.deactivated) == (1, 1)
