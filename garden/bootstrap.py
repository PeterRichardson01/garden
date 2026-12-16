"""Command-line entry point for initializing the Garden database."""

import sqlite3
import sys

from garden.config import ConfigurationError, load_config
from garden.persistence import (
    UnsupportedSchemaVersionError,
    connect,
    initialize_schema,
)


def main() -> int:
    """Initialize the configured database.

    Returns:
        0 on success, or 1 when configuration or database setup fails.
    """
    try:
        config = load_config()
        config.database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = connect(config.database_path)
        try:
            initialize_schema(connection)
        finally:
            connection.close()
    except (
        ConfigurationError,
        OSError,
        sqlite3.Error,
        UnsupportedSchemaVersionError,
    ) as error:
        print(f"Bootstrap failed: {error}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
