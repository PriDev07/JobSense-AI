import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from jobsense.api import app, get_embedder_factory, get_session
from jobsense.ingest import ingest
from jobsense.search import Filters, Mode, reciprocal_rank_fusion, search
from jobsense.sources import Batch, RawJob


def raw(source_id: str, title: str, description: str, **extra: object) -> RawJob:
    return RawJob(
        source_id=source_id,
        title=title,
        company="Acme",
        description=description,
        url=f"https://example.com/{source_id}",
        **extra,
    )


JOBS = [
    raw("py", "Backend Engineer", "Python and Postgres APIs.", location="Berlin", remote=False),
    raw("intern", "Backend Intern", "Python internship.", location="Remote, US", remote=True),
    raw("react", "Frontend Developer", "React and TypeScript.", location="London", remote=True),
    raw("chef", "Head Chef", "Run a busy kitchen.", location="Paris", remote=False),
]


@pytest.fixture
def indexed(engine: Engine, embedder) -> Engine:
    ingest(engine, "demo", [Batch("", JOBS)], embedder)
    return engine


@pytest.fixture
def client(indexed: Engine, embedder):
    def session():
        with Session(indexed) as s:
            yield s

    app.dependency_overrides[get_session] = session
    app.dependency_overrides[get_embedder_factory] = lambda: lambda: embedder
    yield TestClient(app)
    app.dependency_overrides.clear()


def titles(response) -> list[str]:
    assert response.status_code == 200, response.text
    return [r["title"] for r in response.json()["results"]]


def test_keyword_ranks_all_term_matches_above_partial(client: TestClient) -> None:
    response = client.get("/search", params={"q": "backend python internship", "mode": "keyword"})

    assert titles(response) == ["Backend Intern", "Backend Engineer"]
    first, second = response.json()["results"]
    assert first["scores"]["keyword"]["matched_all_terms"]
    assert not second["scores"]["keyword"]["matched_all_terms"]
    assert first["scores"]["semantic"] is None


def test_semantic_orders_by_similarity(client: TestClient) -> None:
    response = client.get("/search", params={"q": "react typescript", "mode": "semantic"})

    assert titles(response)[0] == "Frontend Developer"
    similarities = [r["score"] for r in response.json()["results"]]
    assert similarities == sorted(similarities, reverse=True)


def test_hybrid_reports_both_breakdowns(client: TestClient) -> None:
    response = client.get("/search", params={"q": "backend python"})

    top = response.json()["results"][0]
    keyword, semantic = top["scores"]["keyword"], top["scores"]["semantic"]
    assert top["scores"]["rrf"] == pytest.approx(
        1 / (60 + keyword["rank"]) + 1 / (60 + semantic["rank"])
    )
    # Semantic-only matches still appear, with no keyword breakdown.
    chef = next(r for r in response.json()["results"] if r["title"] == "Head Chef")
    assert chef["scores"]["keyword"] is None


@pytest.mark.parametrize("mode", list(Mode))
def test_filters(client: TestClient, mode: str) -> None:
    params = {"q": "backend python", "mode": mode}

    remote = titles(client.get("/search", params=params | {"remote": "true"}))
    assert "Backend Intern" in remote and "Backend Engineer" not in remote

    onsite = titles(client.get("/search", params=params | {"remote": "false"}))
    assert "Backend Engineer" in onsite and "Backend Intern" not in onsite

    berlin = titles(client.get("/search", params=params | {"location": "berl"}))
    assert berlin == ["Backend Engineer"]


@pytest.mark.parametrize("mode", list(Mode))
def test_empty_result(client: TestClient, mode: str) -> None:
    # "%" is matched literally, not as a wildcard.
    response = client.get("/search", params={"q": "python", "mode": mode, "location": "%"})

    assert response.json()["count"] == 0
    assert response.json()["results"] == []


def test_keyword_with_no_matching_words_is_empty(client: TestClient) -> None:
    assert titles(client.get("/search", params={"q": "zzzz qqqq", "mode": "keyword"})) == []
    assert titles(client.get("/search", params={"q": "the of and", "mode": "keyword"})) == []


def test_inactive_jobs_are_hidden(indexed: Engine, embedder) -> None:
    ingest(indexed, "demo", [Batch("", JOBS[1:])], embedder)

    with Session(indexed) as session:
        for mode in Mode:
            results = search(session, "backend python", mode, Filters(), 10, embedder)
            assert "Backend Engineer" not in [r.title for r in results]


def test_keyword_mode_never_loads_the_model(client: TestClient) -> None:
    def explode():
        raise AssertionError("model loaded")

    app.dependency_overrides[get_embedder_factory] = lambda: explode

    assert titles(client.get("/search", params={"q": "chef", "mode": "keyword"})) == ["Head Chef"]


@pytest.mark.parametrize(
    "params",
    [{}, {"q": "   "}, {"q": "x", "mode": "magic"}, {"q": "x", "limit": 0}],
)
def test_bad_requests(client: TestClient, params: dict) -> None:
    assert client.get("/search", params=params).status_code == 422


def test_reciprocal_rank_fusion() -> None:
    scores = reciprocal_rank_fusion([[1, 2], [2, 3]], k=60)

    assert list(scores) == [2, 1, 3]
    assert scores[2] == pytest.approx(1 / 62 + 1 / 61)
