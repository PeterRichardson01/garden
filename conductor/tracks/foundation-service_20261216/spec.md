# Foundation Service

## Goal

Establish a runnable, tested Python 3.11 foundation for Garden Weather & Action Alerter. The track creates the local configuration, SQLite persistence, command-line bootstrap, security gates, and verification baseline required before Discord and weather integrations are added.

## Requirements

- Create a conventional Python source layout with an importable `garden` package and a `tests/` suite.
- Declare Python `>=3.11` in `pyproject.toml`; configure pytest discovery and Ruff for Python 3.11.
- Add `.gitignore` entries for virtual environments, Python caches, test/format caches, local databases, and `.env` files. Add `.env.example` documenting the required `GARDEN_DATABASE_PATH` without secrets.
- Add `requirements-dev.txt` with exact development-tool pins: `pytest==9.2.0`, `ruff==0.17.7`, `pre-commit==4.7.0`, and `pip-audit==2.10.1`.
- Use `python -m venv .venv` followed by `.venv\Scripts\python -m pip install -r requirements-dev.txt` on Windows, or `.venv/bin/python -m pip install -r requirements-dev.txt` on Raspberry Pi OS.
- Implement typed configuration that reads `GARDEN_DATABASE_PATH` from the environment, rejects a missing, blank, directory, transient SQLite `:memory:`, or `.env` destination with a clear non-zero-error message, and never reads or writes a `.env` file at runtime.
- Provide `python -m garden.bootstrap`, which loads configuration, creates missing parent directories, opens the configured SQLite database, and safely initializes the schema. Repeated successful invocations must preserve data and succeed.
- Initialization assumes one process at a time. If processes initialize the same database concurrently, one may fail; retrying after the successful initialization must work without losing committed data.
- Initialize and version the SQLite schema with these tables:
  - `plants`: identity, required name, optional zone, frost-sensitivity flag, watering interval, last-watered timestamp, and audit timestamps.
  - `watering_logs`: timestamped watering events for exactly one scope—plant, zone, or whole garden—with constraints that preserve the chosen scope and an optional linked plant where applicable.
  - `alert_state`: a unique alert-condition key with sent/cooldown timestamps for later deduplication.
  - `weather_cache`: provider identifier, retrieval timestamp, and cached raw payload for later forecast evaluation.
  - Schema-version metadata, so initialization applies each migration once and rejects an unsupported newer database version rather than modifying it.
- Encapsulate SQLite connections and schema/migration access behind a repository/persistence module; enable foreign-key enforcement on each connection and expose no Discord or weather-provider integration.
- Test configuration failures, initial database creation, all expected tables/constraints, idempotent initialization with preserved data, and unsupported-newer-schema handling.
- Add `.pre-commit-config.yaml` using Gitleaks `v8.30.1`, install the hook, and verify that it scans staged content without finding secrets.
- Add a GitHub Actions workflow that runs on pushes and pull requests; pin `actions/checkout` to `d23441a48e516b6c34aea4fa41551a30e30af803` and `gitleaks/gitleaks-action` to `e0c47f4f8be36e29cdc102c57e68cb5cbf0e8d1e`.
- Audit pinned development dependencies with `pip-audit --strict --no-deps -r requirements-dev.txt`. A finding or unavailable advisory service is failed or not verified, never a pass.

## Verification Baseline

After dependencies are installed, the required task and review commands from the repository root are:

- `.venv\Scripts\python -m ruff format --check .` (formatting; Windows)
- `.venv\Scripts\python -m ruff check .` (linting; Windows)
- `.venv\Scripts\python -m pytest` (tests; Windows)
- `.venv\Scripts\python -m pip_audit --strict --no-deps -r requirements-dev.txt` (dependency audit; Windows)
- On Raspberry Pi OS, replace `.venv\Scripts\python` with `.venv/bin/python`.

There is no separate type checker in this track. Ruff, pytest, and pip-audit must actually run and pass before their baseline entries are marked required in `conductor/tech-stack.md`; a missing Python 3.11 runtime, unavailable dependency installation, or unavailable advisory service is reported as not verified, not as a pass.

## Security Boundaries

Gitleaks scans only content it can inspect, and pip-audit reports known dependency vulnerabilities. These controls reduce exposure but cannot guarantee that the application is uncompromised. A leaked secret must be revoked and rotated even when removed from the repository.

## Out of Scope

- Discord bot connection, slash commands, buttons, or message delivery.
- Weather-provider selection, network requests, scheduling, and alert-rule evaluation.
- A systemd unit, Docker Compose configuration, production secrets, or a custom mobile/web UI.
- Plant-management operations beyond schema and persistence support.
- Branch-protection settings and hosted-secret configuration, which require repository-administrator action outside tracked source files.

## Design

Not applicable: this is backend-only work with no user flow or visual interface.

## Source Notes

- Python 3.11 `venv`: https://docs.python.org/3.11/library/venv.html
- pytest invocation: https://docs.pytest.org/en/stable/how-to/usage.html
- Ruff configuration and check modes: https://docs.astral.sh/ruff/configuration/
- Gitleaks action: https://github.com/gitleaks/gitleaks-action
- pip-audit: https://github.com/pypa/pip-audit
- PyPI metadata consulted for pytest 9.2.0 (Python >=3.10), Ruff 0.17.7 (Python >=3.7), pre-commit 4.7.0 (Python >=3.11), and pip-audit 2.10.1 (Python >=3.10).

## Assumptions & agent-made decisions

## Open questions auto-decided by agent — PLEASE DOUBLE-CHECK
