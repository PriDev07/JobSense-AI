"""A small Gemini client for schema-constrained JSON."""

import json
import time
from collections.abc import Iterator
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from jobsense.config import get_settings

API_URL = "https://generativelanguage.googleapis.com/v1beta/models"
ATTEMPTS = 4

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    def __init__(self, message: str, rate_limited: bool = False) -> None:
        super().__init__(message)
        self.rate_limited = rate_limited


class GeminiClient:
    def __init__(
        self,
        model: str,
        api_key: str,
        client: httpx.Client | None = None,
        backoff_seconds: float = 5,
    ) -> None:
        self.model = model
        self._client = client or httpx.Client(timeout=90)
        self._headers = {"x-goog-api-key": api_key}
        self._backoff = backoff_seconds

    def generate(self, body: dict[str, Any]) -> dict[str, Any]:
        """One generateContent call, retrying rate limits and server errors."""
        url = f"{API_URL}/{self.model}:generateContent"
        for attempt in range(ATTEMPTS):
            try:
                response = self._client.post(url, headers=self._headers, json=body)
            except httpx.TransportError as error:
                if attempt == ATTEMPTS - 1:
                    raise LLMError(f"Gemini unreachable: {error}") from error
            else:
                if response.is_success:
                    return response.json()
                retryable = response.status_code == 429 or response.status_code >= 500
                if not retryable or attempt == ATTEMPTS - 1:
                    raise LLMError(
                        f"Gemini returned HTTP {response.status_code}",
                        rate_limited=response.status_code == 429,
                    )
            time.sleep(self._backoff * 2**attempt)
        raise AssertionError("unreachable")

    def stream(self, body: dict[str, Any]) -> Iterator[dict[str, Any]]:
        """Yield the reply's content parts as they arrive.

        Only failures before the first byte are retried: a half-sent reply cannot be.
        A reply that does not end with finishReason STOP raises, so a cut-off answer
        is never mistaken for a complete one.
        """
        url = f"{API_URL}/{self.model}:streamGenerateContent"
        for attempt in range(ATTEMPTS):
            try:
                with self._client.stream(
                    "POST", url, params={"alt": "sse"}, headers=self._headers, json=body
                ) as response:
                    if response.is_success:
                        reason = None
                        for line in response.iter_lines():
                            if not line.startswith("data: "):
                                continue
                            candidate = json.loads(line[6:]).get("candidates", [{}])[0]
                            reason = candidate.get("finishReason", reason)
                            yield from candidate.get("content", {}).get("parts", [])
                        if reason != "STOP":
                            raise LLMError(f"Gemini stopped early ({reason or 'no reason given'})")
                        return
                    retryable = response.status_code == 429 or response.status_code >= 500
                    if not retryable or attempt == ATTEMPTS - 1:
                        raise LLMError(
                            f"Gemini returned HTTP {response.status_code}",
                            rate_limited=response.status_code == 429,
                        )
            except httpx.TransportError as error:
                raise LLMError(f"Gemini unreachable: {error}") from error
            time.sleep(self._backoff * 2**attempt)

    def generate_json(
        self,
        system: str,
        prompt: str,
        schema: type[T],
        context: dict[str, Any] | None = None,
    ) -> T:
        """Ask for JSON matching `schema`. Invalid output gets one retry with the errors."""
        contents = [{"role": "user", "parts": [{"text": prompt}]}]
        config = {
            "temperature": 0,
            "responseFormat": {
                "text": {"mimeType": "APPLICATION_JSON", "schema": schema.model_json_schema()}
            },
        }
        for attempt in range(2):
            data = self.generate(
                {
                    "systemInstruction": {"parts": [{"text": system}]},
                    "contents": contents,
                    "generationConfig": config,
                }
            )
            try:
                parts = data["candidates"][0]["content"]["parts"]
                reply = "".join(p.get("text", "") for p in parts if not p.get("thought"))
            except (KeyError, IndexError) as error:
                raise LLMError("Gemini returned no content") from error
            try:
                return schema.model_validate_json(reply, context=context)
            except ValidationError as error:
                if attempt == 1:
                    raise LLMError("Gemini output failed validation twice") from error
                problems = error.json(include_url=False, include_input=False)
                contents = [
                    *contents,
                    {"role": "model", "parts": [{"text": reply}]},
                    {
                        "role": "user",
                        "parts": [
                            {"text": f"That was invalid: {problems}\nReturn corrected JSON."}
                        ],
                    },
                ]
        raise AssertionError("unreachable")


def get_llm() -> GeminiClient:
    settings = get_settings()
    if not settings.gemini_api_key:
        raise LLMError("GEMINI_API_KEY is not set")
    return GeminiClient(settings.gemini_model, settings.gemini_api_key.get_secret_value())
