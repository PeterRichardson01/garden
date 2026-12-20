"""SQLite connection and schema management for Garden."""

import pathlib
import sqlite3
import typing

SCHEMA_VERSION = 1


class UnsupportedSchemaVersionError(RuntimeError):
    """Raised when a database schema is newer than this application supports."""


class IncompatibleDatabaseError(RuntimeError):
    """Raised when an existing database does not match the supported schema."""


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
        IncompatibleDatabaseError: If existing tables require a fresh database.
        sqlite3.Error: If a migration cannot be applied.
    """
    current_version = connection.execute("PRAGMA user_version").fetchone()[0]
    if current_version > SCHEMA_VERSION:
        raise UnsupportedSchemaVersionError(
            f"Database schema version {current_version} is newer than "
            f"supported version {SCHEMA_VERSION}."
        )

    _validate_existing_schema(connection, current_version)

    for migration in _MIGRATIONS[current_version:]:
        migration(connection)


def _validate_existing_schema(
    connection: sqlite3.Connection, current_version: int
) -> None:
    """Reject existing databases that cannot be initialized without migration.

    Args:
        connection: Open SQLite connection to validate.
        current_version: Version recorded in the database.

    Raises:
        IncompatibleDatabaseError: If existing tables do not match this schema.
    """
    table_names = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        )
    }
    if not table_names:
        return

    expected_columns = {
        "plant_types": {
            "id",
            "name",
            "count",
            "frost_sensitive",
            "watering_interval_days",
            "last_watered_at",
            "created_at",
            "updated_at",
        },
        "watering_logs": {"id", "scope", "plant_type_id", "watered_at"},
        "alert_state": {"condition_key", "last_sent_at", "cooldown_until"},
        "weather_cache": {"provider_id", "retrieved_at", "payload"},
    }
    compatible = current_version == SCHEMA_VERSION and table_names == set(
        expected_columns
    )
    if compatible:
        plant_types_sql = connection.execute(
            "SELECT sql FROM sqlite_master "
            "WHERE type = 'table' AND name = 'plant_types'"
        ).fetchone()[0]
        compatible = "AUTOINCREMENT" in plant_types_sql.upper()
    if compatible:
        for table_name, columns in expected_columns.items():
            actual_columns = {
                row[1]
                for row in connection.execute(
                    f"PRAGMA table_info({table_name})"
                )
            }
            if actual_columns != columns:
                compatible = False
                break

    if not compatible:
        raise IncompatibleDatabaseError(
            "This database uses an incompatible schema. Use a fresh "
            "database path; the existing database was not modified."
        )


def _create_schema_v1(connection: sqlite3.Connection) -> None:
    """Create the initial storage schema in a single transaction."""
    statements = (
        """
        CREATE TABLE plant_types (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL
                CHECK (length(trim(name)) BETWEEN 1 AND 100),
            count INTEGER NOT NULL
                CHECK (count BETWEEN 1 AND 2147483647),
            frost_sensitive INTEGER NOT NULL DEFAULT 0
                CHECK (frost_sensitive IN (0, 1)),
            watering_interval_days INTEGER NOT NULL
                CHECK (watering_interval_days BETWEEN 1 AND 2147483647),
            last_watered_at TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """,
        """
        CREATE TABLE watering_logs (
            id INTEGER PRIMARY KEY,
            scope TEXT NOT NULL CHECK (scope IN ('type', 'garden')),
            plant_type_id INTEGER
                REFERENCES plant_types(id) ON DELETE CASCADE,
            watered_at TEXT NOT NULL,
            CHECK (
                (scope = 'type' AND plant_type_id IS NOT NULL)
                OR (scope = 'garden' AND plant_type_id IS NULL)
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
