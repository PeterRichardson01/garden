# Persistence

## Purpose

Encapsulate SQLite connections and versioned schema initialization.

## Responsibilities

Enable foreign keys and migrate the plants, watering logs, alert state, and
weather cache tables.

## Key interfaces

`connect(path)` returns a SQLite connection; `initialize_schema(connection)`
applies pending migrations or rejects an unsupported newer schema.

## Depends on / Used by

Uses Python's SQLite library; called by bootstrap and the test suite.

## Code paths

- `garden/persistence.py`
- `tests/test_persistence.py`

## Gotchas

Callers close connections. Migration initialization assumes a single
initializer; `PRAGMA user_version` records the schema version.
