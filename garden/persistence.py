"""SQLite connection and schema management for Garden."""

import pathlib
import sqlite3
import typing

SCHEMA_VERSION = 1


class UnsupportedSchemaVersionError(RuntimeError):
    """Raised when a database schema is newer than this application supports."""


def connect(database_path: pathlib.Path) -> sqlite3.Connection:
    """Open a SQLite database with foreign-key enforcement enabled.

    Args:
        database_path: Filesystem path for the SQLite database.

    Returns:
        An open SQLite connection.
    """
    connection = sqlite3.connect(database_path)
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_schema(connection: sqlite3.Connection) -> None:
    """Apply pending schema migrations to a database connection.

    Args:
        connection: Open SQLite connection to initialize.

    Raises:
        UnsupportedSchemaVersionError: If the database has a newer schema.
        sqlite3.Error: If a migration cannot be applied.
    """
    current_version = connection.execute("PRAGMA user_version").fetchone()[0]
    if current_version > SCHEMA_VERSION:
        raise UnsupportedSchemaVersionError(
            f"Database schema version {current_version} is newer than "
            f"supported version {SCHEMA_VERSION}."
        )

    for migration in _MIGRATIONS[current_version:]:
        migration(connection)


def _create_schema_v1(connection: sqlite3.Connection) -> None:
    """Create the initial storage schema in a single transaction."""
    statements = (
        """
        CREATE TABLE plants (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL CHECK (length(trim(name)) > 0),
            zone TEXT,
            frost_sensitive INTEGER NOT NULL DEFAULT 0
                CHECK (frost_sensitive IN (0, 1)),
            watering_interval_days INTEGER NOT NULL
                CHECK (watering_interval_days > 0),
            last_watered_at TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """,
        """
        CREATE TABLE watering_logs (
            id INTEGER PRIMARY KEY,
            scope TEXT NOT NULL CHECK (scope IN ('plant', 'zone', 'garden')),
            plant_id INTEGER REFERENCES plants(id) ON DELETE RESTRICT,
            zone TEXT,
            watered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            CHECK (
                (scope = 'plant' AND plant_id IS NOT NULL AND zone IS NULL)
                OR (
                    scope = 'zone'
                    AND plant_id IS NULL
                    AND zone IS NOT NULL
                    AND length(trim(zone)) > 0
                )
                OR (scope = 'garden' AND plant_id IS NULL AND zone IS NULL)
            )
        )
        """,
        """
        CREATE TABLE alert_state (
            condition_key TEXT PRIMARY KEY NOT NULL
                CHECK (length(trim(condition_key)) > 0),
            last_sent_at TEXT,
            cooldown_until TEXT
        )
        """,
        """
        CREATE TABLE weather_cache (
            provider_id TEXT PRIMARY KEY NOT NULL
                CHECK (length(trim(provider_id)) > 0),
            retrieved_at TEXT NOT NULL,
            payload TEXT NOT NULL
        )
        """,
    )

    connection.execute("BEGIN IMMEDIATE")
    try:
        for statement in statements:
            connection.execute(statement)
        connection.execute("PRAGMA user_version = 1")
        connection.commit()
    except Exception:
        connection.rollback()
        raise


_MIGRATIONS: tuple[typing.Callable[[sqlite3.Connection], None], ...] = (
    _create_schema_v1,
)
