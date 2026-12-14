import httpx

from jobsense import sources
from jobsense.text import html_to_text


def test_html_to_text_handles_plain_and_escaped_html() -> None:
    assert html_to_text("<p>Hello&nbsp;<b>world</b></p><ul><li>one</li></ul>") == "Hello world\none"
    assert html_to_text("&lt;p&gt;Ship &amp;amp; learn&lt;/p&gt;") == "Ship & learn"


def test_parse_remotive() -> None:
    job = sources.parse_remotive(
        {
            "id": 7,
            "title": " Python Dev ",
            "company_name": "Acme",
            "description": "<p>Code</p>",
            "url": "https://remotive.com/x",
            "category": "Software Development",
            "tags": ["python"],
            "salary": "",
            "candidate_required_location": "Worldwide",
            "publication_date": "2026-12-01T10:00:00",
        }
    )
    assert (job.source_id, job.title, job.remote, job.salary) == ("7", "Python Dev", True, None)
    assert job.tags == ["Software Development", "python"]
    assert job.posted_at is not None and job.posted_at.tzinfo is not None


def test_parse_greenhouse_infers_remote_and_namespaces_ids() -> None:
    job = sources.parse_greenhouse(
        {
            "id": 5,
            "title": "SRE",
            "location": {"name": "Remote - US"},
            "content": "&lt;p&gt;Run things&lt;/p&gt;",
            "absolute_url": "https://example.com/5",
            "departments": [{"name": "Infra"}],
            "updated_at": "2026-12-01T10:00:00-05:00",
        },
        "acme",
    )
    assert (job.source_id, job.company, job.remote) == ("acme:5", "Acme", True)
    assert (job.description, job.tags) == ("Run things", ["Infra"])


def test_arbeitnow_follows_pagination(monkeypatch) -> None:
    monkeypatch.setattr(sources, "PAGE_DELAY_SECONDS", 0)

    def handler(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params["page"])
        item = {"slug": f"job-{page}", "title": "Dev", "company_name": "A", "url": "u"}
        links = {"next": "more" if page < 3 else None}
        return httpx.Response(200, json={"data": [item], "links": links})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    [batch] = list(sources.fetch_arbeitnow(client))

    assert [job.source_id for job in batch.jobs] == ["job-1", "job-2", "job-3"]
