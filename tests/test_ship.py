import importlib.util
from pathlib import Path

from fastapi.testclient import TestClient

from jobsense.api import app


def test_page_is_served_without_a_database() -> None:
    response = TestClient(app).get("/")

    assert response.status_code == 200
    assert "<title>JobSense</title>" in response.text
    assert ".innerHTML" not in response.text  # job text must never be parsed as HTML


def test_results_are_embedded_between_markers() -> None:
    spec = importlib.util.spec_from_file_location("embed", Path("scripts/embed_results.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    readme = "a\n<!-- results:start -->\nold\n<!-- results:end -->\nb"

    updated = module.embed(readme, "# Search evaluation\n\n| mode |")

    assert updated == (
        "a\n<!-- results:start -->\n### Search evaluation\n\n| mode |\n<!-- results:end -->\nb"
    )
