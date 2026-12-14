import importlib.util
from pathlib import Path


def test_results_are_embedded_between_markers() -> None:
    spec = importlib.util.spec_from_file_location("embed", Path("scripts/embed_results.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    readme = "a\n<!-- results:start -->\nold\n<!-- results:end -->\nb"

    updated = module.embed(readme, "# Search evaluation\n\n| mode |")

    assert updated == (
        "a\n<!-- results:start -->\n### Search evaluation\n\n| mode |\n<!-- results:end -->\nb"
    )
