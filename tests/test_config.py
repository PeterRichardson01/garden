"""Tests for application configuration."""

from pathlib import Path

import pytest

from garden.config import ConfigurationError, load_config


def test_load_config_returns_database_path(monkeypatch, tmp_path):
    """Load the configured database path as a Path."""
    database_path = tmp_path / "garden.db"
    monkeypatch.setenv("GARDEN_DATABASE_PATH", str(database_path))

    config = load_config()

    assert config.database_path == database_path
    assert isinstance(config.database_path, Path)


def test_load_config_rejects_missing_database_path(monkeypatch):
    """Require the database path environment variable."""
    monkeypatch.delenv("GARDEN_DATABASE_PATH", raising=False)

    with pytest.raises(ConfigurationError, match="GARDEN_DATABASE_PATH"):
        load_config()


@pytest.mark.parametrize("value", ["", "   "])
def test_load_config_rejects_blank_database_path(monkeypatch, value):
    """Reject empty or whitespace-only database paths."""
    monkeypatch.setenv("GARDEN_DATABASE_PATH", value)

    with pytest.raises(ConfigurationError, match="GARDEN_DATABASE_PATH"):
        load_config()


def test_load_config_rejects_directory_database_path(monkeypatch, tmp_path):
    """Reject a directory as the configured database path."""
    monkeypatch.setenv("GARDEN_DATABASE_PATH", str(tmp_path))

    with pytest.raises(ConfigurationError, match="directory"):
        load_config()


@pytest.mark.parametrize("value", [":memory:", "./:memory:"])
def test_load_config_rejects_transient_database(monkeypatch, value):
    """Reject SQLite's special in-memory database destination."""
    monkeypatch.setenv("GARDEN_DATABASE_PATH", value)

    with pytest.raises(ConfigurationError, match="GARDEN_DATABASE_PATH"):
        load_config()


def test_load_config_rejects_dotenv_database(monkeypatch, tmp_path):
    """Do not permit a .env file to be used as a database."""
    monkeypatch.setenv("GARDEN_DATABASE_PATH", str(tmp_path / ".env"))

    with pytest.raises(ConfigurationError, match="GARDEN_DATABASE_PATH"):
        load_config()


def test_load_config_does_not_read_dotenv_file(monkeypatch, tmp_path):
    """Do not load runtime configuration from a .env file."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GARDEN_DATABASE_PATH", raising=False)
    (tmp_path / ".env").write_text(
        "GARDEN_DATABASE_PATH=from-dotenv.db",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError, match="GARDEN_DATABASE_PATH"):
        load_config()
