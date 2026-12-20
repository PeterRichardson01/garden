"""Tests for the database bootstrap command."""

import os
import pathlib
import subprocess
import sys

import garden.bootstrap
import garden.persistence


def test_main_creates_parent_directories_and_preserves_data(
    monkeypatch, tmp_path
):
    """Initialize nested database paths repeatedly without losing data."""
    database_path = tmp_path / "data" / "nested" / "garden.db"
    monkeypatch.setenv("GARDEN_DATABASE_PATH", str(database_path))

    assert garden.bootstrap.main() == 0
    assert database_path.is_file()

    connection = garden.persistence.connect(database_path)
    try:
        connection.execute(
            "INSERT INTO plant_types "
            "(name, count, watering_interval_days, last_watered_at) "
            "VALUES ('Tomato', 2, 4, '2026-12-16')"
        )
        connection.commit()
    finally:
        connection.close()

    assert garden.bootstrap.main() == 0

    connection = garden.persistence.connect(database_path)
    try:
        plants = connection.execute("SELECT name FROM plant_types").fetchall()
    finally:
        connection.close()
    assert plants == [("Tomato",)]


def test_main_reports_configuration_errors(capsys, monkeypatch):
    """Return a non-zero status and clear message for invalid configuration."""
    monkeypatch.setenv("GARDEN_DATABASE_PATH", "   ")

    assert garden.bootstrap.main() == 1
    assert "GARDEN_DATABASE_PATH" in capsys.readouterr().err


def test_main_rejects_transient_database(capsys, monkeypatch):
    """Never report successful bootstrap for a transient database."""
    monkeypatch.setenv("GARDEN_DATABASE_PATH", ":memory:")

    assert garden.bootstrap.main() == 1
    assert "GARDEN_DATABASE_PATH" in capsys.readouterr().err


def test_main_does_not_create_dotenv_database(capsys, monkeypatch, tmp_path):
    """Reject .env destinations before creating a database."""
    database_path = tmp_path / ".env"
    monkeypatch.setenv("GARDEN_DATABASE_PATH", str(database_path))

    assert garden.bootstrap.main() == 1
    assert "GARDEN_DATABASE_PATH" in capsys.readouterr().err
    assert not database_path.exists()


def test_main_rejects_newer_schema_without_changing_it(
    capsys, monkeypatch, tmp_path
):
    """Report unsupported schemas without modifying the existing database."""
    database_path = tmp_path / "future.db"
    connection = garden.persistence.connect(database_path)
    connection.execute("CREATE TABLE preserved (value TEXT)")
    connection.execute("PRAGMA user_version = 2")
    connection.commit()
    connection.close()
    monkeypatch.setenv("GARDEN_DATABASE_PATH", str(database_path))

    assert garden.bootstrap.main() == 1
    assert "newer than supported version" in capsys.readouterr().err

    connection = garden.persistence.connect(database_path)
    try:
        tables = connection.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        assert tables == [("preserved",)]
        assert connection.execute("PRAGMA user_version").fetchone() == (2,)
    finally:
        connection.close()


def test_main_rejects_incompatible_schema_without_changing_it(
    capsys, monkeypatch, tmp_path
):
    """Report incompatible development databases without changing their data."""
    database_path = tmp_path / "legacy.db"
    connection = garden.persistence.connect(database_path)
    connection.execute(
        "CREATE TABLE plants (id INTEGER PRIMARY KEY, name TEXT, zone TEXT)"
    )
    connection.execute(
        "INSERT INTO plants (name, zone) VALUES ('Rose', 'North')"
    )
    connection.execute("PRAGMA user_version = 1")
    connection.commit()
    connection.close()
    monkeypatch.setenv("GARDEN_DATABASE_PATH", str(database_path))

    assert garden.bootstrap.main() == 1
    assert "fresh database path" in capsys.readouterr().err

    connection = garden.persistence.connect(database_path)
    try:
        assert connection.execute(
            "SELECT name, zone FROM plants"
        ).fetchone() == ("Rose", "North")
        assert connection.execute("PRAGMA user_version").fetchone() == (1,)
    finally:
        connection.close()


def test_module_entry_point_exits_nonzero_without_database_path():
    """Expose configuration failures through the Python module command."""
    environment = os.environ.copy()
    environment.pop("GARDEN_DATABASE_PATH", None)

    result = subprocess.run(
        [sys.executable, "-m", "garden.bootstrap"],
        cwd=pathlib.Path(__file__).resolve().parents[1],
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode != 0
    assert "GARDEN_DATABASE_PATH" in result.stderr


def test_module_entry_point_initializes_database(tmp_path):
    """Initialize nested database paths through the Python module command."""
    database_path = tmp_path / "data" / "garden.db"
    environment = os.environ.copy()
    environment["GARDEN_DATABASE_PATH"] = str(database_path)

    result = subprocess.run(
        [sys.executable, "-m", "garden.bootstrap"],
        cwd=pathlib.Path(__file__).resolve().parents[1],
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert database_path.is_file()
    connection = garden.persistence.connect(database_path)
    try:
        assert connection.execute("PRAGMA user_version").fetchone() == (1,)
    finally:
        connection.close()
