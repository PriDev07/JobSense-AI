"""Fetchers for keyless public job APIs.

A fetcher yields one Batch per feed, and only when that feed was read completely.
Ingestion relies on this: a job missing from a Batch is treated as taken down.

Terms (checked 2026-12-14):
- Remotive: link back and credit Remotive, at most ~4 fetches a day, do not
  resubmit listings to third-party job sites.
- Arbeitnow: keyless; contact them before commercial use.
- Greenhouse: the public Job Board API, one feed per company board.
"""

import logging
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import httpx

from jobsense.config import get_settings
from jobsense.text import html_to_text

log = logging.getLogger(__name__)

PAGE_DELAY_SECONDS = 2.0
MAX_PAGES = 200


@dataclass(frozen=True)
class RawJob:
    source_id: str
    title: str
    company: str
    description: str
    url: str
    location: str = ""
    remote: bool = False
    tags: list[str] = field(default_factory=list)
    salary: str | None = None
    posted_at: datetime | None = None


@dataclass(frozen=True)
class Batch:
    scope: str
    jobs: list[RawJob]


@dataclass(frozen=True)
class FeedError:
    scope: str
    message: str


Feed = Iterator[Batch | FeedError]


def make_client() -> httpx.Client:
    return httpx.Client(timeout=60, headers={"User-Agent": "jobsense/0.1"}, follow_redirects=True)


def get_json(client: httpx.Client, url: str, params: dict[str, Any] | None = None) -> Any:
    """GET with a short backoff on rate limits, server errors and network errors."""
    for attempt in range(4):
        try:
            response = client.get(url, params=params)
            if response.status_code != 429 and response.status_code < 500:
                response.raise_for_status()
                return response.json()
            if attempt == 3:
                response.raise_for_status()
        except httpx.TransportError:
            if attempt == 3:
                raise
        time.sleep(5 * 2**attempt)
    raise AssertionError("unreachable")


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def parse_remotive(item: dict[str, Any]) -> RawJob:
    tags = [item.get("category") or "", *(item.get("tags") or [])]
    return RawJob(
        source_id=str(item["id"]),
        title=item["title"].strip(),
        company=item["company_name"].strip(),
        description=html_to_text(item.get("description") or ""),
        url=item["url"],
        location=item.get("candidate_required_location") or "",
        remote=True,  # Remotive lists remote jobs only.
        tags=[t for t in dict.fromkeys(tags) if t],
        salary=item.get("salary") or None,
        posted_at=parse_iso(item.get("publication_date")),
    )


def parse_arbeitnow(item: dict[str, Any]) -> RawJob:
    created = item.get("created_at")
    tags = [*(item.get("tags") or []), *(item.get("job_types") or [])]
    return RawJob(
        source_id=item["slug"],
        title=item["title"].strip(),
        company=item["company_name"].strip(),
        description=html_to_text(item.get("description") or ""),
        url=item["url"],
        location=item.get("location") or "",
        remote=bool(item.get("remote")),
        tags=list(dict.fromkeys(tags)),
        posted_at=datetime.fromtimestamp(created, UTC) if created else None,
    )


def parse_greenhouse(item: dict[str, Any], board: str) -> RawJob:
    title = item["title"].strip()
    location = (item.get("location") or {}).get("name") or ""
    departments = [d["name"] for d in item.get("departments") or [] if d.get("name")]
    return RawJob(
        source_id=f"{board}:{item['id']}",
        title=title,
        company=(item.get("company_name") or board.title()).strip(),
        description=html_to_text(item.get("content") or ""),
        url=item["absolute_url"],
        location=location,
        # Greenhouse has no remote flag, so this is inferred from the text.
        remote="remote" in f"{title} {location}".lower(),
        tags=departments,
        posted_at=parse_iso(item.get("first_published") or item.get("updated_at")),
    )


def fetch_remotive(client: httpx.Client) -> Feed:
    data = get_json(client, "https://remotive.com/api/remote-jobs")
    yield Batch("", [parse_remotive(item) for item in data["jobs"]])


def fetch_arbeitnow(client: httpx.Client) -> Feed:
    # The feed only advertises a next page, not a total, and page sizes vary.
    jobs: list[RawJob] = []
    for page in range(1, MAX_PAGES + 1):
        data = get_json(client, "https://www.arbeitnow.com/api/job-board-api", {"page": page})
        jobs.extend(parse_arbeitnow(item) for item in data["data"])
        if not data["links"].get("next"):
            break
        time.sleep(PAGE_DELAY_SECONDS)
    else:
        raise RuntimeError(f"Arbeitnow exceeded {MAX_PAGES} pages; refusing a partial snapshot")
    yield Batch("", jobs)


def greenhouse_boards() -> list[str]:
    return [b.strip() for b in get_settings().greenhouse_boards.split(",") if b.strip()]


def fetch_greenhouse(client: httpx.Client) -> Feed:
    for board in greenhouse_boards():
        url = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs"
        try:
            data = get_json(client, url, {"content": "true"})
            yield Batch(board, [parse_greenhouse(item, board) for item in data["jobs"]])
        except (httpx.HTTPError, KeyError, ValueError) as error:
            log.warning("greenhouse board %s failed: %s", board, error)
            yield FeedError(board, str(error))
        time.sleep(PAGE_DELAY_SECONDS / 2)


SOURCES: dict[str, Callable[[httpx.Client], Feed]] = {
    "remotive": fetch_remotive,
    "arbeitnow": fetch_arbeitnow,
    "greenhouse": fetch_greenhouse,
}
