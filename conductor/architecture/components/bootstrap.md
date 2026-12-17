# Bootstrap

## Purpose

Initialize the configured SQLite database from the command line.

## Responsibilities

Load configuration, create parent directories, initialize the schema, close
the connection, and report failures through a non-zero exit status.

## Key interfaces

Run `python -m garden.bootstrap`; `main()` returns `0` on success and `1`
for handled configuration and database errors.

## Depends on / Used by

Depends on configuration and persistence; exercised by the verification suite.

## Code paths

- `garden/bootstrap.py`
- `tests/test_bootstrap.py`

## Gotchas

Initialization is intended for one process at a time; simultaneous first
initializations may require a retry.
