"""Tests for Discord bot configuration and startup."""

import asyncio
import pathlib
import sqlite3
import tomllib

import pytest

import garden.bot
import garden.config
import garden.persistence


def set_bot_environment(monkeypatch, database_path):
    """Set valid non-secret bot configuration for one test."""
    monkeypatch.setenv("GARDEN_DATABASE_PATH", str(database_path))
    monkeypatch.setenv("DISCORD_BOT_TOKEN", " test-token ")
    monkeypatch.setenv("DISCORD_GUILD_ID", "123")
    monkeypatch.setenv("DISCORD_CHANNEL_ID", "456")


def test_load_bot_config_validates_and_returns_required_settings(
    monkeypatch, tmp_path
):
    """Load a trimmed token and positive server/channel IDs."""
    database_path = tmp_path / "garden.db"
    set_bot_environment(monkeypatch, database_path)

    config = garden.config.load_bot_config()

    assert config.database_path == database_path
    assert config.discord_token == "test-token"
    assert config.guild_id == 123
    assert config.channel_id == 456
    assert "test-token" not in repr(config)


@pytest.mark.parametrize(
    ("variable", "value", "message"),
    [
        ("DISCORD_BOT_TOKEN", "  ", "DISCORD_BOT_TOKEN"),
        ("DISCORD_GUILD_ID", "zero", "DISCORD_GUILD_ID"),
        ("DISCORD_GUILD_ID", "0", "DISCORD_GUILD_ID"),
        ("DISCORD_CHANNEL_ID", "-1", "DISCORD_CHANNEL_ID"),
        ("DISCORD_CHANNEL_ID", "1.2", "DISCORD_CHANNEL_ID"),
        ("DISCORD_CHANNEL_ID", "9" * 5000, "DISCORD_CHANNEL_ID"),
    ],
)
def test_load_bot_config_rejects_invalid_settings(
    monkeypatch, tmp_path, variable, value, message
):
    """Name invalid settings without echoing their supplied values."""
    set_bot_environment(monkeypatch, tmp_path / "garden.db")
    monkeypatch.setenv(variable, value)

    with pytest.raises(garden.config.ConfigurationError) as error:
        garden.config.load_bot_config()

    assert message in str(error.value)
    assert value not in str(error.value)


@pytest.mark.parametrize(
    "variable",
    [
        "DISCORD_BOT_TOKEN",
        "DISCORD_GUILD_ID",
        "DISCORD_CHANNEL_ID",
    ],
)
def test_load_bot_config_rejects_missing_required_settings(
    monkeypatch, tmp_path, variable
):
    """Require token, server, and channel configuration for bot startup."""
    set_bot_environment(monkeypatch, tmp_path / "garden.db")
    monkeypatch.delenv(variable)

    with pytest.raises(
        garden.config.ConfigurationError,
        match=variable,
    ):
        garden.config.load_bot_config()


def test_run_bot_initializes_database_and_closes_client_and_connection(
    monkeypatch, tmp_path
):
    """Initialize storage before starting the client and close it on exit."""
    database_path = tmp_path / "nested" / "garden.db"
    config = garden.config.BotConfig(
        database_path=database_path,
        discord_token="secret-token",
        guild_id=123,
        channel_id=456,
    )
    calls = []

    class FakeClient:
        """Record startup and cleanup calls without Discord credentials."""

        async def start(self, token):
            calls.append(("start", token))

        async def close(self):
            calls.append(("close",))

    def create_client(bot_config, connection):
        assert bot_config == config
        assert connection.execute("PRAGMA user_version").fetchone() == (1,)
        calls.append(("create",))
        return FakeClient()

    monkeypatch.setattr(garden.bot, "_create_client", create_client)

    asyncio.run(garden.bot.run_bot(config))

    assert calls == [
        ("create",),
        ("start", "secret-token"),
        ("close",),
    ]
    assert database_path.is_file()


def test_run_bot_closes_database_when_client_creation_fails(
    monkeypatch, tmp_path
):
    """Close the SQLite connection even when client setup fails."""
    config = garden.config.BotConfig(
        database_path=tmp_path / "garden.db",
        discord_token="secret-token",
        guild_id=123,
        channel_id=456,
    )
    captured_connections = []

    def fail_to_create(_config, connection):
        captured_connections.append(connection)
        raise RuntimeError("client setup failed")

    monkeypatch.setattr(garden.bot, "_create_client", fail_to_create)

    with pytest.raises(RuntimeError, match="client setup failed"):
        asyncio.run(garden.bot.run_bot(config))

    with pytest.raises(sqlite3.ProgrammingError):
        captured_connections[0].execute("SELECT 1")


def test_run_bot_closes_client_and_database_when_start_fails(
    monkeypatch, tmp_path
):
    """Release both client and storage when the Discord session fails."""
    config = garden.config.BotConfig(
        database_path=tmp_path / "garden.db",
        discord_token="secret-token",
        guild_id=123,
        channel_id=456,
    )
    calls = []
    connections = []

    class FakeClient:
        """Record cleanup after a simulated connection failure."""

        async def start(self, _token):
            raise RuntimeError("login rejected")

        async def close(self):
            calls.append("close")

    def create_client(_config, connection):
        connections.append(connection)
        return FakeClient()

    monkeypatch.setattr(garden.bot, "_create_client", create_client)

    with pytest.raises(RuntimeError, match="login rejected"):
        asyncio.run(garden.bot.run_bot(config))

    assert calls == ["close"]
    with pytest.raises(sqlite3.ProgrammingError):
        connections[0].execute("SELECT 1")


def test_main_reports_invalid_config_without_echoing_token(capsys, monkeypatch):
    """Return a failure status with safe guidance when setup is incomplete."""
    monkeypatch.delenv("GARDEN_DATABASE_PATH", raising=False)
    monkeypatch.setenv("DISCORD_BOT_TOKEN", "secret-token")

    assert garden.bot.main() == 1
    error = capsys.readouterr().err
    assert "GARDEN_DATABASE_PATH" in error
    assert "secret-token" not in error


def test_main_does_not_echo_runtime_failure_details(monkeypatch, capsys):
    """Avoid exposing tokens or other runtime details in startup output."""
    config = garden.config.BotConfig(
        database_path=pathlib.Path("garden.db"),
        discord_token="secret-token",
        guild_id=123,
        channel_id=456,
    )

    async def fail_to_run(_config):
        raise RuntimeError("secret-token")

    monkeypatch.setattr(garden.config, "load_bot_config", lambda: config)
    monkeypatch.setattr(garden.bot, "run_bot", fail_to_run)

    assert garden.bot.main() == 1
    error = capsys.readouterr().err
    assert "RuntimeError" in error
    assert "secret-token" not in error


def test_project_declares_discord_py_as_a_runtime_dependency():
    """Keep the bot library in installable project metadata."""
    project_root = pathlib.Path(__file__).resolve().parents[1]
    project = tomllib.loads(
        (project_root / "pyproject.toml").read_text(encoding="utf-8")
    )["project"]

    assert any(
        dependency.startswith("discord.py")
        for dependency in project["dependencies"]
    )
