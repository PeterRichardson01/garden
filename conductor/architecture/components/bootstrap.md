# Bootstrap

## Purpose

Initialize the configured SQLite database from the command line and prepare
the database before the Discord client starts.

## Responsibilities

`python -m garden.bootstrap` loads only database configuration, creates parent
directories, initializes the schema, and closes the connection.
`python -m garden.bot` loads bot configuration, initializes storage, starts the
Discord adapter, and closes the client and database connection on shutdown.

## Key interfaces

Run `python -m garden.bootstrap` for standalone schema initialization or
`python -m garden.bot` to start the bot. Both entry points return a non-zero
status for handled setup failures.

## Depends on / Used by

Depends on configuration and persistence. Bot startup also creates the
Discord adapter and keeps the database connection open for command handling.

## Code paths

- `garden/bootstrap.py`
- `garden/bot.py`
- `tests/test_bootstrap.py`
- `tests/test_bot.py`

## Gotchas

Initialization is intended for one process at a time; simultaneous first
initializations may require a retry.
