# Persistence

## Purpose

Encapsulate SQLite connections and versioned schema initialization.

## Responsibilities

Enable foreign keys and initialize `plant_types`, type- and garden-scoped
watering logs, alert state, and weather cache tables.

## Key interfaces

`connect(path)` returns a SQLite connection; `initialize_schema(connection)`
creates the fresh schema or rejects unsupported and incompatible existing
schemas without modifying them. Type watering history cascades with its type.

## Depends on / Used by

Uses Python's SQLite library; called by bootstrap and the test suite.

## Code paths

- `garden/persistence.py`
- `tests/test_persistence.py`
- `garden/inventory.py`
- `tests/test_inventory.py`

## Gotchas

Callers close connections. Migration initialization assumes a single
initializer; `PRAGMA user_version` records the schema version.
