# Configuration

## Purpose

Supply validated database and Discord settings to the bootstrap and bot.

## Responsibilities

`load_config()` reads `GARDEN_DATABASE_PATH` and rejects missing, blank,
directory, transient SQLite, and `.env` database destinations.

`load_bot_config()` additionally reads `DISCORD_BOT_TOKEN`,
`DISCORD_GUILD_ID`, and `DISCORD_CHANNEL_ID`. It validates positive IDs and
keeps the token out of the settings object's representation.

## Key interfaces

`garden.config.load_config()` returns an immutable `Config`.
`garden.config.load_bot_config()` returns an immutable `BotConfig`. Both raise
`ConfigurationError` for invalid configuration.

## Depends on / Used by

Uses Python's environment and filesystem path APIs; used by bootstrap and bot
startup. The runtime does not load `.env` files.

## Code paths

- `garden/config.py`
- `.env.example`
- `tests/test_config.py`
- `tests/test_bot.py`

## Gotchas

The runtime does not load `.env` files. Path resolution checks `.env`
aliases and can fail for inaccessible paths or symlink loops.
