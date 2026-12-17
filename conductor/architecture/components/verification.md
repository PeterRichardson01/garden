# Verification

## Purpose

Check the foundation's behavior and approved project conventions.

## Responsibilities

Exercise configuration, bootstrap, persistence, constraints, and Python
module-import conventions with pytest and Ruff.

## Key interfaces

The required commands and scope are recorded in `conductor/tech-stack.md`;
pytest discovers tests under `tests/`.

## Depends on / Used by

Depends on the foundation modules and pinned development tools; used during
tasks and track review.

## Code paths

- `tests/`
- `pyproject.toml`
- `requirements-dev.txt`
- `conductor/tech-stack.md`

## Gotchas

The import-style tests inspect Python files under `garden/` and `tests/`.
The dependency audit covers direct pins, not transitive dependencies.
