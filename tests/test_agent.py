"""Scripted conversations with a fake model: dispatch, validation, memory, persistence.

These prove the plumbing, not that a real model picks the right tool; see test_agent_live.py.
"""

import json

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from jobsense import agent as agent_module
from jobsense.agent import Agent
from jobsense.api import app, get_embedder_factory, get_llm_client, get_session
from jobsense.ingest import ingest
from jobsense.llm import GeminiClient, LLMError
from jobsense.models import ChatMessage, ToolCall
from jobsense.sources import Batch, RawJob


def call(name: str, **args: object) -> dict:
    return {
        "functionCall": {"name": name, "args": args, "id": f"id-{name}"},
        "thoughtSignature": "s",
    }


def say(text: str) -> dict:
    return {"text": text}


class ScriptedModel:
    """Replays one scripted part per request and records what it was sent."""

    def __init__(self, *parts: dict) -> None:
        self.parts = list(parts)
        self.requests: list[dict] = []
        transport = httpx.MockTransport(self._handle)
        self.llm = GeminiClient("test", "k", httpx.Client(transport=transport), backoff_seconds=0)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(json.loads(request.content))
        content = {"role": "model", "parts": [self.parts.pop(0)]}
        chunk = json.dumps({"candidates": [{"content": content, "finishReason": "STOP"}]})
        return httpx.Response(200, text=f"data: {chunk}\n\n")

    def tool_result(self, index: int = -1) -> dict:
        return self.requests[index]["contents"][-1]["parts"][0]["functionResponse"]["response"]


def raw(source_id: str, title: str, **extra: object) -> RawJob:
    return RawJob(
        source_id=source_id,
        title=title,
        company="Acme",
        description=f"{title} using Python.",
        url=f"https://example.com/{source_id}",
        **extra,
    )


@pytest.fixture
def indexed(engine: Engine, embedder) -> Engine:
    jobs = [
        raw("1", "Backend Engineer Office", location="Berlin"),
        raw("2", "Backend Engineer Remote", location="Remote, Germany", remote=True),
    ]
    ingest(engine, "demo", [Batch("", jobs)], embedder)
    return engine


def chat(engine: Engine, embedder, model: ScriptedModel, message: str, session_id: str = "s1"):
    with Session(engine) as session:
        return Agent(session, model.llm, embedder).chat(session_id, message)


def test_remote_only_stays_in_effect_across_turns(indexed: Engine, embedder) -> None:
    first = ScriptedModel(call("save_preference", key="remote_only", value="true"), say("Noted."))
    chat(indexed, embedder, first, "I want remote only")

    # The model forgets to pass the filter; the server applies it anyway.
    second = ScriptedModel(call("search_jobs", query="backend"), say("Here."))
    turn = chat(indexed, embedder, second, "find backend jobs")

    assert [job.title for job in turn.jobs] == ["Backend Engineer Remote"]
    assert second.tool_result()["applied_filters"] == {"remote": True, "location": None}
    assert "remote_only" in second.requests[0]["systemInstruction"]["parts"][0]["text"]
    # Turn one is replayed, including the signed tool call.
    history = second.requests[0]["contents"]
    assert history[0]["parts"][0]["text"] == "I want remote only"
    assert history[1]["parts"][0]["thoughtSignature"] == "s"


def test_explicit_filter_beats_preference_and_sessions_are_separate(
    indexed: Engine, embedder
) -> None:
    setup = ScriptedModel(call("save_preference", key="remote_only", value="true"), say("ok"))
    chat(indexed, embedder, setup, "remote only")

    override = ScriptedModel(
        call("search_jobs", query="backend", filters={"remote": False}), say("ok")
    )
    turn = chat(indexed, embedder, override, "show office jobs just this once")
    assert [job.title for job in turn.jobs] == ["Backend Engineer Office"]

    other = ScriptedModel(call("search_jobs", query="backend"), say("ok"))
    assert len(chat(indexed, embedder, other, "backend", "s2").jobs) == 2


def test_preference_can_be_cleared(indexed: Engine, embedder) -> None:
    model = ScriptedModel(
        call("save_preference", key="location", value="Berlin"),
        call("save_preference", key="location", value=""),
        call("search_jobs", query="backend"),
        say("ok"),
    )

    assert len(chat(indexed, embedder, model, "anywhere is fine").jobs) == 2


def test_get_job(indexed: Engine, embedder) -> None:
    model = ScriptedModel(call("get_job", id=1), say("ok"), call("get_job", id=999), say("no"))

    chat(indexed, embedder, model, "tell me about job 1")
    assert model.tool_result()["description"].endswith("using Python.")

    turn = chat(indexed, embedder, model, "and 999?")
    assert turn.tool_calls[0].error["type"] == "not_found"


@pytest.mark.parametrize(
    ("bad_call", "error_type"),
    [
        (call("search_jobs"), "invalid_arguments"),
        (call("search_jobs", query="x", salary=1), "invalid_arguments"),
        (call("save_preference", key="remote_only", value="yes please"), "invalid_arguments"),
        (call("save_preference", key="shoe_size", value="9"), "invalid_arguments"),
        (call("drop_tables"), "unknown_tool"),
    ],
)
def test_bad_calls_return_structured_errors(
    indexed: Engine, embedder, bad_call: dict, error_type: str
) -> None:
    model = ScriptedModel(bad_call, say("Sorry."))

    turn = chat(indexed, embedder, model, "hi")

    assert model.tool_result()["error"]["type"] == error_type
    assert turn.reply == "Sorry."
    with Session(indexed) as session:
        logged = session.scalars(select(ToolCall)).one()
    assert logged.error["type"] == error_type


def test_runaway_tool_loop_stops_and_saves_no_history(indexed: Engine, embedder) -> None:
    model = ScriptedModel(*[call("get_job", id=1)] * (agent_module.MAX_TOOL_ROUNDS + 1))

    with pytest.raises(LLMError, match="no answer"):
        chat(indexed, embedder, model, "loop")

    with Session(indexed) as session:
        assert session.scalars(select(ChatMessage)).all() == []


def test_history_keeps_only_recent_whole_turns(indexed: Engine, embedder, monkeypatch) -> None:
    monkeypatch.setattr(agent_module, "HISTORY_TURNS", 2)
    for i in range(3):
        chat(indexed, embedder, ScriptedModel(say(f"reply {i}")), f"message {i}")

    model = ScriptedModel(say("ok"))
    chat(indexed, embedder, model, "now")

    texts = [c["parts"][0]["text"] for c in model.requests[0]["contents"]]
    assert texts == ["message 1", "reply 1", "message 2", "reply 2", "now"]


def test_chat_endpoint(indexed: Engine, embedder) -> None:
    model = ScriptedModel(call("search_jobs", query="backend", limit=1), say("One job."))

    def session():
        with Session(indexed) as s:
            yield s

    app.dependency_overrides[get_session] = session
    app.dependency_overrides[get_embedder_factory] = lambda: lambda: embedder
    app.dependency_overrides[get_llm_client] = lambda: model.llm
    try:
        client = TestClient(app)
        body = client.post("/chat", json={"session_id": "abc", "message": "backend"}).json()
        bad = client.post("/chat", json={"session_id": "a b", "message": "x"})
    finally:
        app.dependency_overrides.clear()

    assert body["reply"] == "One job." and len(body["jobs"]) == 1
    assert body["tool_calls"][0]["name"] == "search_jobs"
    assert bad.status_code == 422


def test_stream_history_and_preference_removal(indexed: Engine, embedder) -> None:
    model = ScriptedModel(
        call("save_preference", key="location", value="Berlin"),
        call("search_jobs", query="backend"),
        say("One in Berlin."),
    )

    def session():
        with Session(indexed) as s:
            yield s

    app.dependency_overrides[get_session] = session
    app.dependency_overrides[get_embedder_factory] = lambda: lambda: embedder
    app.dependency_overrides[get_llm_client] = lambda: model.llm
    try:
        client = TestClient(app)
        stream = client.post("/chat/stream", json={"session_id": "s9", "message": "Berlin only"})
        stored = client.get("/chat/s9").json()
        removed = client.delete("/chat/s9/preferences/location").json()
    finally:
        app.dependency_overrides.clear()

    events = [json.loads(line[6:]) for line in stream.text.splitlines() if line]
    assert [e["type"] for e in events] == [
        "tool_start",
        "tool_end",
        "tool_start",
        "tool_end",
        "text",
        "done",
    ]
    assert events[3]["jobs"][0]["title"] == "Backend Engineer Office"

    user, assistant = stored["messages"]
    assert (user["text"], assistant["text"]) == ("Berlin only", "One in Berlin.")
    assert [c["name"] for c in assistant["tool_calls"]] == ["save_preference", "search_jobs"]
    assert assistant["jobs"][0]["title"] == "Backend Engineer Office"
    assert stored["preferences"] == {"location": "Berlin"}
    assert removed == {"preferences": {}}


def test_stream_reports_model_failure_as_an_event(indexed: Engine, embedder) -> None:
    transport = httpx.MockTransport(lambda request: httpx.Response(429))
    llm = GeminiClient("test", "k", httpx.Client(transport=transport), backoff_seconds=0)

    with Session(indexed) as session, pytest.raises(LLMError) as error:
        Agent(session, llm, embedder).chat("s1", "hi")

    assert error.value.rate_limited


@pytest.mark.parametrize("reason", ["MAX_TOKENS", None])
def test_cut_off_reply_is_not_saved(indexed: Engine, embedder, reason: str | None) -> None:
    candidate = {"content": {"role": "model", "parts": [say("I have saved your")]}}
    if reason:
        candidate["finishReason"] = reason
    body = f"data: {json.dumps({'candidates': [candidate]})}\n\n"
    transport = httpx.MockTransport(lambda request: httpx.Response(200, text=body))
    llm = GeminiClient("test", "k", httpx.Client(transport=transport))

    with Session(indexed) as session:
        with pytest.raises(LLMError, match="stopped early"):
            Agent(session, llm, embedder).chat("s1", "hi")
        assert session.scalars(select(ChatMessage)).all() == []
