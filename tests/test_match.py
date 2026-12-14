import json

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from jobsense.api import app, get_embedder_factory, get_llm_client, get_session
from jobsense.config import get_settings
from jobsense.eval import files, label
from jobsense.eval.__main__ import RERANKED, evaluate, llm_reranker, to_markdown
from jobsense.ingest import ingest
from jobsense.llm import GeminiClient, LLMError
from jobsense.match import extract_profile, matched_skills, seniority_mismatch
from jobsense.sources import Batch, RawJob

PROFILE = {
    "skills": ["Python", "Postgres"],
    "seniority": "intern",
    "roles_wanted": ["Backend Engineer"],
    "locations": ["Berlin"],
    "remote_preference": "no_preference",
}


def fake_llm(*replies: object) -> tuple[GeminiClient, list[dict]]:
    """A Gemini client that answers with `replies` in order and records requests."""
    queue, sent = list(replies), []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        reply = queue.pop(0)
        if isinstance(reply, int):
            return httpx.Response(reply)
        text = reply if isinstance(reply, str) else json.dumps(reply)
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": text}]}}]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    return GeminiClient("test-model", "k", client, backoff_seconds=0), sent


def test_invalid_output_is_retried_once() -> None:
    llm, sent = fake_llm({"skills": "python"}, PROFILE)

    assert extract_profile(llm, "I write Python").skills == ["Python", "Postgres"]
    assert len(sent) == 2
    assert "That was invalid" in sent[1]["contents"][-1]["parts"][0]["text"]


def test_invalid_twice_gives_up() -> None:
    llm, sent = fake_llm("not json", "still not")

    with pytest.raises(LLMError, match="twice"):
        extract_profile(llm, "x")
    assert len(sent) == 2


def test_rate_limit_is_retried() -> None:
    llm, sent = fake_llm(429, PROFILE)

    assert extract_profile(llm, "x").seniority == "intern"
    assert len(sent) == 2


def test_skills_match_whole_words() -> None:
    text = "We use C++, Node.js and go to market fast."

    assert matched_skills(["C", "c++", "node.js", "Go", "Java"], text) == ["c++", "node.js"]


def test_seniority_mismatch() -> None:
    assert seniority_mismatch("intern", "Senior Backend Engineer")
    assert seniority_mismatch("senior", "Software Engineer Intern")
    assert not seniority_mismatch("intern", "Internal Tools Engineer")
    assert not seniority_mismatch("unknown", "Staff Engineer")


def raw(source_id: str, title: str, description: str, **extra: object) -> RawJob:
    return RawJob(
        source_id=source_id,
        title=title,
        company="Acme",
        description=description,
        url=f"https://example.com/{source_id}",
        **extra,
    )


@pytest.fixture
def indexed(engine: Engine, embedder) -> Engine:
    jobs = [
        raw("1", "Senior Backend Engineer", "Python and Postgres APIs.", location="Berlin"),
        raw("2", "Backend Engineer Intern", "Python and Postgres APIs.", location="Berlin"),
        raw("3", "Head Chef", "Run a kitchen.", location="Paris", remote=True),
    ]
    ingest(engine, "demo", [Batch("", jobs)], embedder)
    return engine


def post_match(indexed: Engine, embedder, llm: GeminiClient, **body: object) -> httpx.Response:
    def session():
        with Session(indexed) as s:
            yield s

    app.dependency_overrides[get_session] = session
    app.dependency_overrides[get_embedder_factory] = lambda: lambda: embedder
    app.dependency_overrides[get_llm_client] = lambda: llm
    try:
        text = "Python student looking for a backend internship in Berlin."
        return TestClient(app).post("/match", json={"text": text} | body)
    finally:
        app.dependency_overrides.clear()


def judgements(*pairs: tuple[int, int]) -> dict:
    return {"jobs": [{"job_id": i, "fit": fit, "why": f"why {i}"} for i, fit in pairs]}


def test_match_without_rerank(indexed: Engine, embedder) -> None:
    llm, sent = fake_llm(PROFILE)

    body = post_match(indexed, embedder, llm, rerank=False).json()

    assert [r["title"] for r in body["results"]][0] == "Backend Engineer Intern"
    top = body["results"][0]["breakdown"]
    assert top["matched_skills"] == ["Python", "Postgres"] and top["location_match"]
    senior = next(r for r in body["results"] if r["title"].startswith("Senior"))
    assert senior["breakdown"]["seniority_mismatch"]
    assert not body["reranked"] and len(sent) == 1


def test_match_reranks_and_explains(indexed: Engine, embedder) -> None:
    llm, _ = fake_llm(PROFILE, judgements((1, 9), (2, 5), (3, 0)))

    body = post_match(indexed, embedder, llm, limit=2).json()

    assert body["reranked"]
    assert [(r["id"], r["fit"], r["why"]) for r in body["results"]] == [
        (1, 9, "why 1"),
        (2, 5, "why 2"),
    ]


def test_rerank_with_unknown_ids_falls_back(indexed: Engine, embedder) -> None:
    llm, _ = fake_llm(PROFILE, judgements((99, 9)), judgements((99, 9)))

    body = post_match(indexed, embedder, llm).json()

    assert not body["reranked"] and "validation" in body["rerank_error"]
    assert body["results"][0]["why"] is None and len(body["results"]) == 3


def test_remote_only_profile_filters(indexed: Engine, embedder) -> None:
    llm, _ = fake_llm(PROFILE | {"remote_preference": "remote_only"})

    body = post_match(indexed, embedder, llm, rerank=False).json()

    assert [r["title"] for r in body["results"]] == ["Head Chef"]


def test_match_extraction_failure_is_502(indexed: Engine, embedder) -> None:
    llm, _ = fake_llm(400)

    assert post_match(indexed, embedder, llm).status_code == 502


def test_eval_scores_the_reranker(indexed: Engine, embedder) -> None:
    llm, _ = fake_llm(judgements((1, 1), (2, 10), (3, 0)))
    labels = {("q1", "demo/2"): 2, ("q1", "demo/1"): 0, ("q1", "demo/3"): 0}
    with Session(indexed) as session:
        report = evaluate(session, {"q1": "python"}, labels, embedder, llm_reranker(session, llm))

    assert report.scores["q1"][RERANKED]["MRR@10"] == 1.0
    assert "| hybrid+rerank |" in to_markdown(report, {"q1": "python"}, "test")


def test_extra_sheet_only_has_unseen_rows(indexed: Engine, embedder, monkeypatch, tmp_path) -> None:
    for name in ("SHEET", "RERANK_SHEET", "QRELS", "QUERIES"):
        monkeypatch.setattr(files, name, tmp_path / name)
    files.QUERIES.write_text('{"id": "q1", "query": "python"}\n')
    monkeypatch.setattr(label, "make_engine", lambda: indexed)
    monkeypatch.setattr(label, "get_embedder", lambda: embedder)
    seen = [{"query_id": "q1", "job_key": "demo/1", "relevance": ""}]
    files.write_rows(files.SHEET, label.SHEET_FIELDS, seen)

    label.extra()

    assert sorted(r["job_key"] for r in files.read_rows(files.RERANK_SHEET)) == [
        "demo/2",
        "demo/3",
    ]


def test_match_accepts_an_edited_profile_without_extraction(indexed: Engine, embedder) -> None:
    llm, sent = fake_llm()

    body = post_match(indexed, embedder, llm, text=None, profile=PROFILE, rerank=False).json()

    assert sent == [] and body["profile"] == PROFILE
    assert body["results"][0]["tags"] == []


def test_match_needs_exactly_one_input(indexed: Engine, embedder) -> None:
    llm, _ = fake_llm()

    assert post_match(indexed, embedder, llm, profile=PROFILE).status_code == 422
    assert post_match(indexed, embedder, llm, text=None).status_code == 422


def test_gemini_rate_limit_is_passed_on(indexed: Engine, embedder) -> None:
    llm, _ = fake_llm(429, 429, 429, 429)

    response = post_match(indexed, embedder, llm)

    assert response.status_code == 429 and response.headers["Retry-After"] == "60"


def test_per_client_limit(indexed: Engine, embedder, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "llm_requests_per_minute", 1)
    llm, _ = fake_llm(PROFILE)

    assert post_match(indexed, embedder, llm, rerank=False).status_code == 200
    blocked = post_match(indexed, embedder, llm, rerank=False)

    assert blocked.status_code == 429 and int(blocked.headers["Retry-After"]) > 0
