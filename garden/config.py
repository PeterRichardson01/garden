"""Environment-backed application configuration."""

import dataclasses
import os
import pathlib


class ConfigurationError(ValueError):
    """Raised when required application configuration is invalid."""


@dataclasses.dataclass(frozen=True)
class Config:
    """Validated application configuration."""

    database_path: pathlib.Path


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
