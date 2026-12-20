"""Command-line entry point for initializing the Garden database."""

import sqlite3
import sys

import garden.config
import garden.persistence


def main() -> int:
    """Initialize the configured database.

    Returns:
        0 on success, or 1 when configuration or database setup fails.
    """
    try:
        config = garden.config.load_config()
        config.database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = garden.persistence.connect(config.database_path)
        try:
            garden.persistence.initialize_schema(connection)
        finally:
            connection.close()
    except (
        garden.config.ConfigurationError,
        OSError,
        sqlite3.Error,
        garden.persistence.IncompatibleDatabaseError,
        garden.persistence.UnsupportedSchemaVersionError,
    ) as error:
        print(f"Bootstrap failed: {error}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
