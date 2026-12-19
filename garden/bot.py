"""Startup entry point for the Garden Discord bot."""

import asyncio
import sqlite3
import sys
import typing

import garden.config
import garden.persistence


class _BotClient(typing.Protocol):
    """Minimum asynchronous client interface used by startup."""

    async def start(self, token: str) -> None:
        """Connect the client using the configured token."""

    async def close(self) -> None:
        """Close the client and release its resources."""


def main() -> int:
    """Load configuration and run the bot until it stops.

    Returns:
        Zero on normal shutdown or one when startup fails.
    """
    try:
        config = garden.config.load_bot_config()
        asyncio.run(run_bot(config))
    except (
        garden.config.ConfigurationError,
        garden.persistence.IncompatibleDatabaseError,
        garden.persistence.UnsupportedSchemaVersionError,
        OSError,
        sqlite3.Error,
    ) as error:
        print(f"Bot startup failed: {error}", file=sys.stderr)
        return 1
    except Exception as error:
        print(
            "Bot startup failed "
            f"({type(error).__name__}). Check Discord configuration and "
            "network access.",
            file=sys.stderr,
        )
        return 1
    return 0


async def run_bot(config: garden.config.BotConfig) -> None:
    """Initialize storage, start the Discord client, and release resources.

    Args:
        config: Validated database and Discord settings.

    Raises:
        OSError: If the database directory cannot be created.
        sqlite3.Error: If the database cannot be initialized.
        Exception: If client creation or startup fails.
    """
    config.database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = garden.persistence.connect(config.database_path)
    try:
        garden.persistence.initialize_schema(connection)
        client = _create_client(config, connection)
        try:
            await client.start(config.discord_token)
        finally:
            await client.close()
    finally:
        connection.close()


def _create_client(
    config: garden.config.BotConfig,
    connection: sqlite3.Connection,
) -> _BotClient:
    """Create the Discord adapter lazily to keep startup tests offline."""
    import garden.discord_app

    return garden.discord_app.create_bot(config, connection)


if __name__ == "__main__":
    raise SystemExit(main())
