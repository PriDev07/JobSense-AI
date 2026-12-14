import json

import httpx

from jobsense.embeddings import GeminiEmbedder


def test_gemini_batches_and_prefixes_by_task() -> None:
    sent: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-goog-api-key"] == "test-key"
        requests = json.loads(request.content)["requests"]
        sent.extend(requests)
        return httpx.Response(200, json={"embeddings": [{"values": [1.0]} for _ in requests]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    embedder = GeminiEmbedder("gemini-embedding-2", "test-key", 384, client)

    assert len(embedder.embed_documents(["doc"] * 150)) == 150
    assert sent[0]["content"]["parts"][0]["text"] == "title: none | text: doc"
    assert sent[0]["outputDimensionality"] == 384

    embedder.embed_query("python")
    assert sent[-1]["content"]["parts"][0]["text"] == "task: search result | query: python"
