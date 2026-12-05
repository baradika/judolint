"""Initialize the SQLite schema: ``python -m scripts.init_db``."""

from __future__ import annotations

from judolint.config import get_settings
from judolint.db import configure_database, init_db


def main() -> None:
    settings = get_settings()
    configure_database(settings.database_url)
    init_db()
    print(f"skema database siap di {settings.database_url}")


if __name__ == "__main__":
    main()
