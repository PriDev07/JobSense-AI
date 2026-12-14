"""Endpoints added for the web app."""

import json
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from jobsense.api import app, get_embedder_factory, get_session
from jobsense.eval import files
from jobsense.eval.__main__ import evaluate, to_json
from jobsense.ingest import ingest
from jobsense.sources import Batch, RawJob


def raw(source_id: str, title: str, days_old: int = 1, **extra: object) -> RawJob:
    return RawJob(
        source_id=source_id,
        title=title,
        company="Acme",
        description=f"{title} using Python.",
        url=f"https://example.com/{source_id}",
        tags=["Engineering"],
        posted_at=datetime.now(UTC) - timedelta(days=days_old),
        **extra,
    )


@pytest.fixture
def client(engine: Engine, embedder):
    jobs = [
        raw("1", "Python Backend Engineer", days_old=40),
        raw("2", "Python Backend Developer", days_old=10),
        raw("3", "Python Data Engineer", days_old=2),
        raw("4", "Python Backend Engineer", days_old=3, location="Berlin"),
    ]
    ingest(engine, "demo", [Batch("", jobs)], embedder)

    def session():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[get_session] = session
    app.dependency_overrides[get_embedder_factory] = lambda: lambda: embedder
    yield TestClient(app)
    app.dependency_overrides.clear()


def search(client: TestClient, **params: object) -> dict:
    response = client.get("/search", params={"q": "python"} | params)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize("mode", ["keyword", "semantic", "hybrid"])
def test_pages_do_not_overlap(client: TestClient, mode: str) -> None:
    first = search(client, mode=mode, limit=3)
    second = search(client, mode=mode, limit=3, offset=3)

    ids = [r["id"] for r in first["results"] + second["results"]]
    assert len(set(ids)) == 4
    assert (first["has_more"], second["has_more"]) == (True, False)
    assert first["results"][0]["tags"] == ["Engineering"]


def test_sort_by_newest_and_posted_filter(client: TestClient) -> None:
    newest = search(client, sort="newest")["results"]
    dates = [r["posted_at"] for r in newest]
    assert dates == sorted(dates, reverse=True)

    recent = search(client, posted_within_days=7)["results"]
    assert len(recent) == 2


def test_job_detail(client: TestClient) -> None:
    job_id = search(client)["results"][0]["id"]

    body = client.get(f"/jobs/{job_id}").json()

    assert body["description"].endswith("using Python.") and body["is_active"]
    assert client.get("/jobs/999999").status_code == 404


def test_similar_skips_itself_and_repeats_of_the_role(client: TestClient) -> None:
    jobs = {r["location"]: r for r in search(client, limit=10)["results"]}
    berlin = jobs["Berlin"]

    similar = client.get(f"/jobs/{berlin['id']}/similar").json()["results"]

    assert sorted(j["title"] for j in similar) == [
        "Python Backend Developer",
        "Python Data Engineer",
    ]
    assert client.get("/jobs/999999/similar").status_code == 404


def test_cors_allows_only_listed_origins(client: TestClient) -> None:
    allowed = client.get("/health", headers={"Origin": "http://localhost:3000"})
    other = client.get("/health", headers={"Origin": "https://evil.example"})

    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "access-control-allow-origin" not in other.headers


def test_eval_results_are_served_only_when_they_exist(
    client: TestClient, engine: Engine, embedder, monkeypatch, tmp_path
) -> None:
    path = tmp_path / "results.json"
    monkeypatch.setattr(files, "RESULTS_JSON", path)
    assert client.get("/eval/results").json() == {"available": False}

    labels = {("q1", "demo/1"): 2}
    with Session(engine) as session:
        report = evaluate(session, {"q1": "python"}, labels, embedder)
    path.write_text(json.dumps(to_json(report, {"q1": "python"}, {"active_jobs": 4})))

    body = client.get("/eval/results").json()
    assert body["available"] and body["queries_evaluated"] == 1
    assert [m["mode"] for m in body["modes"]] == ["keyword", "semantic", "hybrid"]
