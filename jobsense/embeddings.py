"""Embedding providers: a local model by default, Gemini optionally."""

import time
from collections.abc import Sequence
from typing import Protocol

import httpx

from jobsense.config import get_settings

# bge-small reads at most 512 tokens, so sending more text is wasted work.
MAX_EMBED_CHARS = 2000

# BAAI's recommended instruction for short queries searching longer passages.
# fastembed does not add it for this model.
BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models"
GEMINI_BATCH = 100


class Embedder(Protocol):
    model_name: str

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    def embed_query(self, query: str) -> list[float]: ...


def job_text(title: str, company: str, location: str, tags: list[str], description: str) -> str:
    header = f"{title} at {company}. Location: {location}. Tags: {', '.join(tags)}."
    return f"{header}\n{description}"[:MAX_EMBED_CHARS]


class LocalEmbedder:
    def __init__(self, model_name: str, cache_dir: str) -> None:
        from fastembed import TextEmbedding  # slow import, only needed here

        self.model_name = model_name
        self._model = TextEmbedding(model_name=model_name, cache_dir=cache_dir)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self._model.embed(list(texts), batch_size=32)]

    def embed_query(self, query: str) -> list[float]:
        prefix = BGE_QUERY_PREFIX if "bge-" in self.model_name and "-en" in self.model_name else ""
        return self.embed_documents([prefix + query])[0]


class GeminiEmbedder:
    """gemini-embedding-2 over REST. It takes the task as a text prefix, not a parameter."""

    def __init__(
        self, model_name: str, api_key: str, dim: int, client: httpx.Client | None = None
    ) -> None:
        self.model_name = model_name
        self._dim = dim
        self._client = client or httpx.Client(timeout=60)
        self._headers = {"x-goog-api-key": api_key}

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return self._embed([f"title: none | text: {t}" for t in texts])

    def embed_query(self, query: str) -> list[float]:
        return self._embed([f"task: search result | query: {query}"])[0]

    def _embed(self, texts: list[str]) -> list[list[float]]:
        model = f"models/{self.model_name}"
        vectors: list[list[float]] = []
        for start in range(0, len(texts), GEMINI_BATCH):
            requests = [
                {
                    "model": model,
                    "content": {"parts": [{"text": t}]},
                    "outputDimensionality": self._dim,
                }
                for t in texts[start : start + GEMINI_BATCH]
            ]
            vectors.extend(e["values"] for e in self._post(requests)["embeddings"])
        return vectors

    def _post(self, requests: list[dict]) -> dict:
        url = f"{GEMINI_URL}/{self.model_name}:batchEmbedContents"
        for attempt in range(5):
            response = self._client.post(url, headers=self._headers, json={"requests": requests})
            if response.status_code != 429 or attempt == 4:
                break
            time.sleep(10 * 2**attempt)  # free tier rate limit
        response.raise_for_status()
        return response.json()


def get_embedder() -> Embedder:
    settings = get_settings()
    if settings.embedding_provider == "local":
        return LocalEmbedder(settings.embedding_model, str(settings.model_cache_dir))
    if settings.embedding_provider == "gemini":
        if not settings.gemini_api_key:
            raise ValueError("EMBEDDING_PROVIDER=gemini needs GEMINI_API_KEY")
        if not settings.embedding_model.startswith("gemini-"):
            raise ValueError("EMBEDDING_PROVIDER=gemini needs EMBEDDING_MODEL=gemini-embedding-2")
        return GeminiEmbedder(
            settings.embedding_model,
            settings.gemini_api_key.get_secret_value(),
            settings.embedding_dim,
        )
    raise ValueError(f"Unsupported EMBEDDING_PROVIDER: {settings.embedding_provider!r}")
