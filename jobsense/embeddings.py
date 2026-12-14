"""Embedding providers."""

from collections.abc import Sequence
from typing import Protocol

from jobsense.config import get_settings

# bge-small reads at most 512 tokens, so sending more text is wasted work.
MAX_EMBED_CHARS = 2000


class Embedder(Protocol):
    model_name: str

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...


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


def get_embedder() -> Embedder:
    settings = get_settings()
    if settings.embedding_provider != "local":
        raise ValueError(f"Unsupported EMBEDDING_PROVIDER: {settings.embedding_provider!r}")
    return LocalEmbedder(settings.embedding_model, str(settings.model_cache_dir))
