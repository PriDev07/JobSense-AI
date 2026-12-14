"""Local Postgres 16 + pgvector for machines without Docker.

python scripts/devdb.py start   # prints the DATABASE_URL to put in .env
python scripts/devdb.py stop
"""

import sys
from pathlib import Path

import pgserver

# Outside the repo: Postgres is unhappy with spaces in its data path.
DATA_DIR = Path.home() / ".jobsense" / "pgdata"


def main(command: str) -> None:
    DATA_DIR.parent.mkdir(parents=True, exist_ok=True)
    if command == "start":
        server = pgserver.get_server(DATA_DIR, cleanup_mode=None)  # keep running
        print(server.get_uri().replace("postgresql://", "postgresql+psycopg://", 1))
    elif command == "stop":
        pgserver.get_server(DATA_DIR, cleanup_mode="stop").cleanup()
        print("stopped")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
