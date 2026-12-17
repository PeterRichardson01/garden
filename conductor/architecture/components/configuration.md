# Configuration

## Purpose

Supply a validated database location to the bootstrap.

## Responsibilities

Read `GARDEN_DATABASE_PATH` from the environment and reject missing, blank,
directory, transient SQLite, and `.env` database destinations.

## Key interfaces

`garden.config.load_config()` returns an immutable `Config` or raises
`ConfigurationError`.

## Depends on / Used by

Uses Python's environment and filesystem path APIs; used by bootstrap.

## Code paths

- `garden/config.py`
- `.env.example`
- `tests/test_config.py`

## Gotchas

The runtime does not load `.env` files. Path resolution checks `.env`
aliases and can fail for inaccessible paths or symlink loops.
