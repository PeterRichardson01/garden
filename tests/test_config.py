"""Tests for application configuration."""

import pathlib

import pytest

import garden.config as garden_config


def test_load_config_returns_database_path(monkeypatch, tmp_path):
    """Load the configured database path as a Path."""
    database_path = tmp_path / "garden.db"
    monkeypatch.setenv("GARDEN_DATABASE_PATH", str(database_path))

    config = garden_config.load_config()

    assert config.database_path == database_path
    assert isinstance(config.database_path, pathlib.Path)


def test_load_config_rejects_missing_database_path(monkeypatch):
    """Require the database path environment variable."""
    monkeypatch.delenv("GARDEN_DATABASE_PATH", raising=False)

    with pytest.raises(
        garden_config.ConfigurationError, match="GARDEN_DATABASE_PATH"
    ):
        garden_config.load_config()


@pytest.mark.parametrize("value", ["", "   "])
def test_load_config_rejects_blank_database_path(monkeypatch, value):
    """Reject empty or whitespace-only database paths."""
    monkeypatch.setenv("GARDEN_DATABASE_PATH", value)

    with pytest.raises(
        garden_config.ConfigurationError, match="GARDEN_DATABASE_PATH"
    ):
        garden_config.load_config()


def test_load_config_rejects_directory_database_path(monkeypatch, tmp_path):
    """Reject a directory as the configured database path."""
    monkeypatch.setenv("GARDEN_DATABASE_PATH", str(tmp_path))

    with pytest.raises(garden_config.ConfigurationError, match="directory"):
        garden_config.load_config()


@pytest.mark.parametrize("value", [":memory:", "./:memory:"])
def test_load_config_rejects_transient_database(monkeypatch, value):
    """Reject SQLite's special in-memory database destination."""
    monkeypatch.setenv("GARDEN_DATABASE_PATH", value)

    with pytest.raises(
        garden_config.ConfigurationError, match="GARDEN_DATABASE_PATH"
    ):
        garden_config.load_config()


def test_load_config_rejects_dotenv_database(monkeypatch, tmp_path):
    """Do not permit a .env file to be used as a database."""
    monkeypatch.setenv("GARDEN_DATABASE_PATH", str(tmp_path / ".env"))

    with pytest.raises(
        garden_config.ConfigurationError, match="GARDEN_DATABASE_PATH"
    ):
        garden_config.load_config()


@pytest.mark.parametrize(
    ("database_name", "resolved_name"),
    [(".env", "data.db"), ("alias.db", ".env")],
)
def test_load_config_rejects_dotenv_symlink_name(
    monkeypatch, tmp_path, database_name, resolved_name
):
    """Reject both .env symlink names and aliases pointing to .env."""
    database_path = tmp_path / database_name
    monkeypatch.setenv("GARDEN_DATABASE_PATH", str(database_path))
    with monkeypatch.context() as patch:
        patch.setattr(
            pathlib.Path, "resolve", lambda self: tmp_path / resolved_name
        )
        with pytest.raises(
            garden_config.ConfigurationError, match="GARDEN_DATABASE_PATH"
        ):
            garden_config.load_config()


def test_load_config_reports_symlink_resolution_loop(monkeypatch, tmp_path):
    """Convert path-resolution loops into a clear configuration error."""
    monkeypatch.setenv("GARDEN_DATABASE_PATH", str(tmp_path / "alias.db"))
    with monkeypatch.context() as patch:

        def raise_loop(self):
            raise RuntimeError("Symlink loop")

        patch.setattr(pathlib.Path, "resolve", raise_loop)
        with pytest.raises(
            garden_config.ConfigurationError, match="GARDEN_DATABASE_PATH"
        ):
            garden_config.load_config()


def test_load_config_does_not_read_dotenv_file(monkeypatch, tmp_path):
    """Do not load runtime configuration from a .env file."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GARDEN_DATABASE_PATH", raising=False)
    (tmp_path / ".env").write_text(
        "GARDEN_DATABASE_PATH=from-dotenv.db",
        encoding="utf-8",
    )

    with pytest.raises(
        garden_config.ConfigurationError, match="GARDEN_DATABASE_PATH"
    ):
        garden_config.load_config()
