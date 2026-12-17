# Implementation Plan: Foundation Service

## Phase 1: Project Foundation [checkpoint: 454091f]

- [x] Task: Create the Python 3.11 project layout, `pyproject.toml` pytest/Ruff configuration, `.gitignore`, `.env.example`, and pinned `requirements-dev.txt` for pytest 9.2.0, Ruff 0.17.7, pre-commit 4.7.0, and pip-audit 2.10.1; install the approved tools and run version/help checks. [host-integration] 56cfc04
- [x] Task: Implement and test typed environment configuration that validates `GARDEN_DATABASE_PATH`. [backend-logic] 454091f

## Phase 2: Persistent Storage [checkpoint: 5d940fc]

- [x] Task: Implement and test the SQLite connection, versioned schema initialization, and repository boundary for the four v1 storage tables. [backend-logic] aa0b084
- [x] Task: Implement and test the bootstrap module that validates configuration, creates parent directories, and initializes the database idempotently. [backend-logic] 5d940fc

## Phase 3: Security Gates [checkpoint: 6cd70ef]

- [x] Task: Add the Gitleaks pre-commit configuration, install the hook, and verify it scans the staged repository content without finding secrets. [host-integration] 20007dd
- [x] Task: Add a GitHub Actions security workflow that runs SHA-pinned checkout and Gitleaks on pushes and pull requests, and audits the pinned requirements with pip-audit. [host-integration] 068f619
- [x] Task: Run and document `pip-audit --strict --no-deps -r requirements-dev.txt`; make a finding or unavailable network advisory service a failed or not-verified outcome, never a pass. [host-integration] 6cd70ef
  - Outcome: passed with no known vulnerabilities in the pinned direct requirements; details in [security-audit.md](./security-audit.md).

## Phase 4: Baseline Verification [checkpoint: 7c08b5b]

- [x] Task: Run the approved non-mutating format, lint, test, and dependency-audit commands; record their actual outcomes and the accepted commands in `conductor/tech-stack.md`. [host-integration] 7c08b5b

## Delivery Notes

- The security workflow will pin `actions/checkout` to `d23441a48e516b6c34aea4fa41551a30e30af803` and `gitleaks/gitleaks-action` to `e0c47f4f8be36e29cdc102c57e68cb5cbf0e8d1e`.
- The pre-commit hook will reference Gitleaks `v8.30.1`. Gitleaks scans only what it can inspect and pip-audit reports known dependency vulnerabilities; neither guarantees an uncompromised application or replaces revocation and rotation after an exposure.
- Backend-logic tasks follow the workflow’s strict test-first loop. Tooling, hook, CI, and verification tasks are host/tool integration work; their evidence is actual commands and results.
- No phase has a manual checkpoint because the track has no end-to-end flow or UI/API combination.

## Review Fixes [checkpoint: fd181aa]

- [x] Task: Record the approved single-process initialization scope and preserve the historical task-commit deviation without rewriting history. [host-integration] b96e13f
- [x] Task: Reject transient and `.env` database destinations, test those failures, and correct the existing plant-constraint tests. [backend-logic] f11edb0
- [x] Task: Ignore environment-file variants while retaining the tracked example, and verify Git's ignore behavior. [host-integration] b26eda8
- [x] Task: Align changed Python imports with the confirmed module-import style and verify that rule. [backend-logic] 5603a99
- [x] Task: Reject an `.env` database path even when it resolves to another filename. [backend-logic] a6db73a
- [x] Task: Ensure the import-style check accepts valid relative submodule imports. [backend-logic] fd181aa
- [x] Task: Report a database-path symlink loop as a clear configuration error. [backend-logic] b830984
