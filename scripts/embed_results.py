"""Copy eval/results.md into the README, so no number is ever typed by hand."""

from pathlib import Path

START, END = "<!-- results:start -->", "<!-- results:end -->"


def embed(readme: str, results: str) -> str:
    before, rest = readme.split(START)
    _, after = rest.split(END)
    # Demote headings so the report nests under the README's own section.
    body = "\n".join(f"##{line}" if line.startswith("#") else line for line in results.splitlines())
    return f"{before}{START}\n{body}\n{END}{after}"


def main() -> None:
    results = Path("eval/results.md")
    if not results.exists():
        raise SystemExit("eval/results.md does not exist yet; run `make eval` first")
    readme = Path("README.md")
    readme.write_text(embed(readme.read_text(), results.read_text()))


if __name__ == "__main__":
    main()
