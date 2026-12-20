# Technology Stack

## Runtime and Language

- **Language:** Python `>=3.11`; verified with Python 3.11.9 on Windows
- **Runtime host:** Raspberry Pi OS (64-bit) on a Raspberry Pi
- **Service model:** One headless, asynchronous Python process

## Application Components

- **Discord interface:** `discord.py`, using Discord slash commands, message components, and an asynchronous background scheduler
- **Weather integration:** A public weather API, accessed over HTTPS; provider remains to be selected
- **Persistence:** SQLite for plants, watering logs, alert state, and cached forecasts
- **Rules:** Application-owned weather and care-rule engine with alert cooldown and deduplication
- **Deployment:** systemd or Docker Compose with automatic restart; final option remains to be selected

## Client Surface

- A private Discord channel accessed through the existing iOS and Android Discord apps
- No dedicated web or native mobile client in v1

## Versions and Configuration Status

- **Python:** `>=3.11` (project requirement); development verified on 3.11.9.
- **discord.py:** `>=2.7,<3.0` selected for the Discord bot integration.
- **Development tools:** pytest 9.2.0, Ruff 0.17.7, pre-commit 4.7.0, and pip-audit 2.10.1, pinned in `requirements-dev.txt`.
- **Remaining application choices:** Weather provider and deployment choice remain unselected.

## Verification Commands

Run commands from the repository root after installing `requirements-dev.txt`.
On Raspberry Pi OS, replace `.venv\Scripts\python` with `.venv/bin/python`.

| Category | Command | Working directory / scope | When | Status | Verified outcome / notes |
| --- | --- | --- | --- | --- | --- |
| Formatting | `.venv\Scripts\python -m ruff format --check .` | Repository root / project | Task and phase checkpoint | required | Passed 2026-12-16; 21 files already formatted. |
| Linting | `.venv\Scripts\python -m ruff check .` | Repository root / project | Task and phase checkpoint | required | Passed 2026-12-16. |
| Type checking / compilation | Not configured | Repository root / project | Track review | deferred | No separate type checker is included in this track. |
| Tests | `.venv\Scripts\python -m pytest` | Repository root / project | Task, phase checkpoint, and track review | required | Passed 2026-12-16; 17 tests passed. |
| Dependency audit | `.venv\Scripts\python -m pip_audit --strict --no-deps -r requirements-dev.txt` | Repository root / pinned direct requirements | Task, phase checkpoint, and track review | required | Passed 2026-12-16; no known vulnerabilities found. `--no-deps` excludes transitive dependencies; pip-audit warned that pins are not hash-locked. |
| Staged secret scan | Installed pre-commit hook using Gitleaks v8.30.1 | Repository root / staged Git content | Every commit | required | Staged-content scans passed during implementation commits. |

The GitHub Actions security workflow is configured to run on pushes and pull
requests. Its hosted execution has not been verified from this local worktree.
