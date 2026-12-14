"""Scripted conversations against the real model: does it call the right tool?

Skipped unless RUN_LIVE_TESTS=1, because it needs GEMINI_API_KEY and uses quota:

    RUN_LIVE_TESTS=1 uv run pytest tests/test_agent_live.py -v
"""

import os

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from jobsense.agent import Agent, Turn
from jobsense.ingest import ingest
from jobsense.llm import get_llm
from jobsense.sources import Batch, RawJob

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_LIVE_TESTS") != "1", reason="set RUN_LIVE_TESTS=1 to call Gemini"
)


@pytest.fixture
def say(engine: Engine, embedder):
    jobs = [
        RawJob(
            source_id=str(i),
            title=title,
            company="Acme",
            description=f"{title}. Python and Postgres.",
            url=f"https://example.com/{i}",
            location=location,
            remote=remote,
        )
        for i, (title, location, remote) in enumerate(
            [
                ("Backend Engineer", "Berlin", False),
                ("Backend Engineer", "Remote", True),
                ("Data Engineer", "Remote", True),
            ],
            start=1,
        )
    ]
    ingest(engine, "demo", [Batch("", jobs)], embedder)
    llm = get_llm()

    def send(message: str) -> Turn:
        with Session(engine) as session:
            return Agent(session, llm, embedder).chat("live", message)

    return send


def calls(turn: Turn, name: str) -> list[dict]:
    return [c.args for c in turn.tool_calls if c.name == name and c.error is None]


def test_search_request_searches(say) -> None:
    [args] = calls(say("Find me backend engineer jobs"), "search_jobs")

    assert "backend" in args["query"].lower()


def test_stated_preference_is_saved_and_kept(say) -> None:
    first = say("From now on I only want remote jobs.")
    assert {"key": "remote_only", "value": "true"} in calls(first, "save_preference")

    second = say("Show me backend roles.")
    assert calls(second, "search_jobs")
    assert second.jobs and all(job.remote for job in second.jobs)


def test_location_goes_into_filters(say) -> None:
    turn = say("Search for backend jobs in Berlin, just this once.")

    args = calls(turn, "search_jobs")[0]
    assert args["filters"]["location"].lower() == "berlin"


def test_details_request_reads_the_job(say) -> None:
    say("Find me data engineer jobs")

    turn = say("Tell me more about the data engineer one")

    assert calls(turn, "get_job") == [{"id": 3}]


def test_small_talk_calls_nothing(say) -> None:
    assert say("Thanks, that's all for now!").tool_calls == []


def test_one_off_search_is_not_saved_as_a_preference(say) -> None:
    turn = say("Find me backend roles using Python.")

    assert calls(turn, "search_jobs")
    assert calls(turn, "save_preference") == []
