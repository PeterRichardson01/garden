"""Tests for the Garden launcher configuration and process handoff."""

import pathlib
import sys
import types

import scripts.start_garden


def test_launcher_uses_complete_process_environment_without_dotenv(
    monkeypatch, tmp_path
):
    """Start from shell settings without requiring a checkout-local file."""
    monkeypatch.setenv("GARDEN_DATABASE_PATH", str(tmp_path / "garden.db"))
    monkeypatch.setenv("DISCORD_BOT_TOKEN", "test-token")
    monkeypatch.setenv("DISCORD_GUILD_ID", "123")
    monkeypatch.setenv("DISCORD_CHANNEL_ID", "456")
    monkeypatch.setattr(sys, "argv", ["start_garden.py"])
    monkeypatch.setattr(
        scripts.start_garden,
        "_find_python_executable",
        lambda _root: pathlib.Path("python"),
    )
    monkeypatch.setattr(
        scripts.start_garden,
        "_find_environment_file",
        lambda *_args: (_ for _ in ()).throw(
            AssertionError("The launcher should not need a .env file.")
        ),
    )
    child_processes = []

    def run_child(command, **kwargs):
        """Capture child invocations without starting external processes."""
        child_processes.append((command, kwargs))
        return types.SimpleNamespace(returncode=0)

    monkeypatch.setattr(scripts.start_garden.subprocess, "run", run_child)

    assert scripts.start_garden.main() == 0
    assert [command[1:] for command, _kwargs in child_processes] == [
        ["-m", "garden.bootstrap"],
        ["-m", "garden.bot"],
    ]
