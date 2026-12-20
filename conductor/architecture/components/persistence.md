# Persistence

## Purpose

Encapsulate SQLite connections and versioned schema initialization.

## Responsibilities

Enable foreign keys and initialize `plant_types`, type- and garden-scoped
watering logs, alert state, and weather cache tables. Plant-type IDs use
`AUTOINCREMENT` so a pending confirmation cannot target a later replacement
record by a reused ID.

## Key interfaces

`connect(path)` returns a SQLite connection; `initialize_schema(connection)`
creates the fresh schema or rejects unsupported and incompatible existing
schemas without modifying them. Existing plant-type tables without the
non-reused ID behavior are incompatible and require a fresh database path.
Type watering history cascades with its type.

## Depends on / Used by

Uses Python's SQLite library; called by bootstrap and the test suite.

## Code paths

- `garden/persistence.py`
- `tests/test_persistence.py`
- `garden/inventory.py`
- `tests/test_inventory.py`

## Gotchas

Callers close connections. Migration initialization assumes a single
initializer; `PRAGMA user_version` records the schema version. The inventory
layer performs writes under `BEGIN IMMEDIATE` and can compare a selected
`PlantType` snapshot before edit or deletion to reject stale actions.
