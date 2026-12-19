"""Environment-backed application configuration."""

import dataclasses
import os
import pathlib
import re


class ConfigurationError(ValueError):
    """Raised when required application configuration is invalid."""


@dataclasses.dataclass(frozen=True)
class Config:
    """Validated application configuration."""

    database_path: pathlib.Path


@dataclasses.dataclass(frozen=True)
class BotConfig:
    """Validated settings required to run the Discord bot."""

    database_path: pathlib.Path
    discord_token: str = dataclasses.field(repr=False)
    guild_id: int
    channel_id: int


def load_config() -> Config:
    """Load and validate application configuration from the environment.

    Returns:
        The validated application configuration.

    Raises:
        ConfigurationError: If the database path is missing, blank, a
            directory, transient, or an environment file.
    """
    raw_database_path = os.environ.get("GARDEN_DATABASE_PATH")
    if raw_database_path is None or not raw_database_path.strip():
        raise ConfigurationError(
            "GARDEN_DATABASE_PATH must be set to a non-blank file path."
        )

    database_path = pathlib.Path(raw_database_path)
    if str(database_path) == ":memory:":
        raise ConfigurationError(
            "GARDEN_DATABASE_PATH must name a persistent database file."
        )
    dotenv_name = os.path.normcase(".env")
    if os.path.normcase(database_path.name) == dotenv_name:
        raise ConfigurationError(
            "GARDEN_DATABASE_PATH must not refer to a .env file."
        )
    try:
        resolved_name = os.path.normcase(database_path.resolve().name)
    except (OSError, RuntimeError) as error:
        raise ConfigurationError(
            "GARDEN_DATABASE_PATH could not be resolved."
        ) from error
    if resolved_name == dotenv_name:
        raise ConfigurationError(
            "GARDEN_DATABASE_PATH must not refer to a .env file."
        )
    if database_path.is_dir():
        raise ConfigurationError(
            "GARDEN_DATABASE_PATH must be a file path, not a directory."
        )

    return Config(database_path=database_path)


def load_bot_config() -> BotConfig:
    """Load database and Discord settings without revealing the bot token.

    Returns:
        Validated database, token, server, and channel settings.

    Raises:
        ConfigurationError: If any required bot setting is missing or invalid.
    """
    base_config = load_config()
    token = os.environ.get("DISCORD_BOT_TOKEN")
    if token is None or not token.strip():
        raise ConfigurationError(
            "DISCORD_BOT_TOKEN must be set to a non-blank bot token."
        )

    return BotConfig(
        database_path=base_config.database_path,
        discord_token=token.strip(),
        guild_id=_load_discord_id("DISCORD_GUILD_ID"),
        channel_id=_load_discord_id("DISCORD_CHANNEL_ID"),
    )


def _load_discord_id(environment_name: str) -> int:
    """Parse a positive Discord ID without including its value in errors."""
    value = os.environ.get(environment_name)
    if value is None or re.fullmatch(r"[0-9]+", value.strip()) is None:
        raise ConfigurationError(
            f"{environment_name} must be set to a positive integer ID."
        )

    try:
        discord_id = int(value.strip())
    except ValueError as error:
        raise ConfigurationError(
            f"{environment_name} must be set to a positive integer ID."
        ) from error
    if discord_id < 1:
        raise ConfigurationError(
            f"{environment_name} must be set to a positive integer ID."
        )
    return discord_id
