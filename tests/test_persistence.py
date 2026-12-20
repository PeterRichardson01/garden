"""Tests for SQLite persistence and schema management."""

import sqlite3

import pytest

import garden.persistence


@pytest.fixture
def database(tmp_path):
    """Provide a database initialized with the current schema."""
    connection = garden.persistence.connect(tmp_path / "garden.db")
    garden.persistence.initialize_schema(connection)
    yield connection
    connection.close()


def test_connect_creates_database_and_enables_foreign_keys_each_time(
    tmp_path,
):
    """Create the database file and enforce foreign keys on every connection."""
    database_path = tmp_path / "garden.db"

    first_connection = garden.persistence.connect(database_path)
    try:
        assert database_path.is_file()
        assert first_connection.execute("PRAGMA foreign_keys").fetchone() == (
            1,
        )
    finally:
        first_connection.close()

    second_connection = garden.persistence.connect(database_path)
    try:
        assert second_connection.execute("PRAGMA foreign_keys").fetchone() == (
            1,
        )
    finally:
        second_connection.close()


def test_initialize_schema_creates_versioned_storage_tables(database):
    """Create plant-type storage without zones and record its version."""
    table_names = {
        row[0]
        for row in database.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        )
    }

    assert table_names == {
        "plant_types",
        "watering_logs",
        "alert_state",
        "weather_cache",
    }
    assert database.execute("PRAGMA user_version").fetchone() == (1,)
    plant_types_sql = database.execute(
        "SELECT sql FROM sqlite_master WHERE name = 'plant_types'"
    ).fetchone()[0]
    assert "AUTOINCREMENT" in plant_types_sql.upper()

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
        "watering_logs": {
            "id",
            "scope",
            "plant_type_id",
            "watered_at",
        },
        "alert_state": {
            "condition_key",
            "last_sent_at",
            "cooldown_until",
        },
        "weather_cache": {"provider_id", "retrieved_at", "payload"},
    }
    for table_name, required_columns in expected_columns.items():
        columns = {
            row[1]
            for row in database.execute(f"PRAGMA table_info({table_name})")
        }
        assert columns == required_columns


def test_schema_constraints_preserve_type_and_garden_watering_scopes(database):
    """Reject invalid type data and ambiguous watering scopes."""
    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            "INSERT INTO plant_types (name, count, watering_interval_days) "
            "VALUES ('Rose', 1, 7)"
        )
    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            "INSERT INTO plant_types "
            "(name, count, watering_interval_days) VALUES ('   ', 1, 7)"
        )
    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            "INSERT INTO plant_types "
            "(name, count, frost_sensitive, watering_interval_days) "
            "VALUES ('Rose', 1, 2, 7)"
        )
    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            "INSERT INTO plant_types "
            "(name, count, watering_interval_days) VALUES ('Rose', 0, 7)"
        )
    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            "INSERT INTO plant_types "
            "(name, count, watering_interval_days) VALUES ('Rose', 1, 0)"
        )

    type_id = database.execute(
        "INSERT INTO plant_types "
        "(name, count, watering_interval_days, last_watered_at) "
        "VALUES ('Rose', 2, 7, '2026-12-16')"
    ).lastrowid

    database.execute(
        "INSERT INTO watering_logs "
        "(scope, plant_type_id, watered_at) VALUES (?, ?, ?)",
        ("type", type_id, "2026-12-16"),
    )
    database.execute(
        "INSERT INTO watering_logs (scope, watered_at) VALUES (?, ?)",
        ("garden", "2026-12-16"),
    )

    invalid_scopes = [
        ("type", None, "2026-12-16"),
        ("garden", type_id, "2026-12-16"),
        ("unknown", None, "2026-12-16"),
    ]
    for invalid_scope in invalid_scopes:
        with pytest.raises(sqlite3.IntegrityError):
            database.execute(
                "INSERT INTO watering_logs "
                "(scope, plant_type_id, watered_at) VALUES (?, ?, ?)",
                invalid_scope,
            )

    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            "INSERT INTO watering_logs "
            "(scope, plant_type_id, watered_at) VALUES (?, ?, ?)",
            ("type", type_id + 100, "2026-12-16"),
        )


def test_alert_state_is_unique_and_weather_cache_keeps_raw_payload(database):
    """Enforce unique alert keys and preserve cached payload text."""
    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            "INSERT INTO alert_state (condition_key) VALUES ('   ')"
        )
    database.execute(
        "INSERT INTO alert_state (condition_key) VALUES (?)",
        ("frost:2026-12-16",),
    )
    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            "INSERT INTO alert_state (condition_key) VALUES (?)",
            ("frost:2026-12-16",),
        )

    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            "INSERT INTO weather_cache "
            "(provider_id, retrieved_at, payload) VALUES (' ', ?, ?)",
            ("2026-12-16T12:00:00Z", "{}"),
        )
    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            "INSERT INTO weather_cache (provider_id, retrieved_at) "
            "VALUES (?, ?)",
            ("weather-source", "2026-12-16T12:00:00Z"),
        )

    raw_payload = '{"forecast":[{"temperature":-1}]}'
    database.execute(
        "INSERT INTO weather_cache (provider_id, retrieved_at, payload) "
        "VALUES (?, ?, ?)",
        ("weather-source", "2026-12-16T12:00:00Z", raw_payload),
    )
    stored_payload = database.execute(
        "SELECT payload FROM weather_cache WHERE provider_id = ?",
        ("weather-source",),
    ).fetchone()

    assert stored_payload == (raw_payload,)
    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            "INSERT INTO weather_cache "
            "(provider_id, retrieved_at, payload) VALUES (?, ?, ?)",
            ("weather-source", "2026-12-16T13:00:00Z", "{}"),
        )


def test_initialize_schema_is_idempotent_and_preserves_data(database):
    """Keep existing data when schema initialization runs again."""
    database.execute(
        "INSERT INTO plant_types "
        "(name, count, watering_interval_days, last_watered_at) "
        "VALUES ('Lavender', 3, 10, '2026-12-16')"
    )
    initial_plant = database.execute(
        "SELECT id, name, count FROM plant_types"
    ).fetchone()

    garden.persistence.initialize_schema(database)

    assert (
        database.execute("SELECT id, name, count FROM plant_types").fetchone()
        == initial_plant
    )
    assert database.execute("PRAGMA user_version").fetchone() == (1,)


def test_initialize_schema_rejects_newer_version_without_modification(
    tmp_path,
):
    """Reject a newer schema version before creating or changing tables."""
    connection = garden.persistence.connect(tmp_path / "future.db")
    connection.execute("CREATE TABLE preserved (value TEXT)")
    connection.execute("PRAGMA user_version = 2")

    try:
        with pytest.raises(garden.persistence.UnsupportedSchemaVersionError):
            garden.persistence.initialize_schema(connection)

        table_names = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        assert table_names == {"preserved"}
        assert connection.execute("PRAGMA user_version").fetchone() == (2,)
    finally:
        connection.close()


def test_initialize_schema_rejects_legacy_schema_without_modification(
    tmp_path,
):
    """Require a fresh database instead of changing an old development DB."""
    database_path = tmp_path / "legacy.db"
    connection = garden.persistence.connect(database_path)
    connection.executescript(
        """
        CREATE TABLE plants (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            zone TEXT,
            frost_sensitive INTEGER NOT NULL DEFAULT 0,
            watering_interval_days INTEGER NOT NULL,
            last_watered_at TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE watering_logs (
            id INTEGER PRIMARY KEY,
            scope TEXT NOT NULL,
            plant_id INTEGER,
            zone TEXT,
            watered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        INSERT INTO plants (name, zone, watering_interval_days)
        VALUES ('Rose', 'North', 7);
        PRAGMA user_version = 1;
        """
    )
    connection.commit()

    try:
        with pytest.raises(
            garden.persistence.IncompatibleDatabaseError,
            match="fresh database",
        ):
            garden.persistence.initialize_schema(connection)

        assert connection.execute(
            "SELECT name, zone FROM plants"
        ).fetchone() == ("Rose", "North")
        assert connection.execute("PRAGMA user_version").fetchone() == (1,)
        assert {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            )
        } == {"plants", "watering_logs"}
    finally:
        connection.close()
