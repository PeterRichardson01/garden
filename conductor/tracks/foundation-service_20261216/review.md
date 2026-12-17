# Review: Foundation Service

Reviewed the track worktree against base
`3f496e66f9819d0c0f1156491bdd6ccfe428f24e`, including review fixes.
The registry and metadata retain their pre-existing awaiting-review edits.

## Plan Compliance

- **Medium — `conductor/tracks/foundation-service_20261216/plan.md:15`:**
  Historical task commit `20007dd` changed the plan as well as the hook
  configuration, contrary to the task-only commit procedure. Reverting that
  commit would also affect historical plan state. The history was preserved,
  not rewritten.

All original task artifacts are present. Review-fix task commits and
checkpoints are recorded in `plan.md:31-39`. The formerly reported
`:memory:`, `.env` database destination, and `.env.*` ignore issues were
corrected in `f11edb0`, `a6db73a`, `b830984`, and `b26eda8`.

## Code Quality

Clean against the revised single-process requirement.

`garden/persistence.py:38-46` still allows one of two simultaneous first-time
initializers to fail. The user explicitly accepted that behavior and approved
the single-process clarification in `spec.md:16`. A controlled two-connection
reproduction produced one success and one `table plants already exists`
error; a subsequent initialization succeeded and preserved a committed plant.
This is an accepted limitation, not a claim of concurrent initialization
support.

## Style/Guidelines

The reported symbol-import deviations were corrected in `5603a99`; the
relative-import check was corrected in `fd181aa`. Ruff formatting and lint
pass, and the new import-convention tests pass.

- **Medium — `conductor/code_styleguides/python.md:8`:** The guide mentions
  Pylint, but `conductor/tech-stack.md:33-40` selects Ruff and does not
  record Pylint as a required check. No Pylint executable was found on PATH;
  its execution is **not verified**, not a pass. No tool was installed or
  configuration changed during review.

## Security

Clean for the reviewed diff. `.env`, `.env.local`, and `.env.production`
are ignored; `.env.example` remains eligible for tracking. An actual
`git check-ignore -q --no-index` check verified each case. No committed
credential, PII in logs, or injection path was identified. Gitleaks scans
passed, but are not a guarantee that no secret exists.

## Verification Baseline

All results below are from actual reviewer executions in the Windows track
worktree, not documentation walkthroughs. The approved baseline records
Raspberry Pi OS command equivalents but not a separate required Pi run.
After explicit approval, the reviewer reran every required check; the
outcomes below include that final pass.

| Command | Scope | Outcome |
| --- | --- | --- |
| `.venv\Scripts\python -m ruff format --check .` | Repository / project | **Pass** — 23 files already formatted. |
| `.venv\Scripts\python -m ruff check .` | Repository / project | **Pass** — all checks passed. |
| `.venv\Scripts\python -m pytest` | Repository / full configured suite | **Pass** — 28 passed. |
| `.venv\Scripts\python -m pip_audit --strict --no-deps -r requirements-dev.txt` | Pinned direct development requirements | **Pass** — no known vulnerabilities; transitive dependencies excluded and pins are not hash-locked. |
| `.venv\Scripts\python -m pre_commit run --hook-stage pre-commit` | Staged repository content in a temporary Git index | **Pass** — Gitleaks passed during the initial review. An isolated index was used; the real index was unchanged. Subsequent actual review-fix commits also ran the installed pre-commit hook successfully on their staged content. |
| No command configured | Separate type checking / compilation | **Deferred** — `conductor/tech-stack.md:37` records no separate type checker for this track. |
| Pylint; no command configured | Python style-guide suggestion, outside the required baseline | **Not verified** — no executable was found on PATH; Ruff is the recorded required linter. |

Python 3.11.9, pytest 9.2.0, Ruff 0.17.7, pre-commit 4.7.0, and pip-audit
2.10.1 were observed in actual executions. Historical implementation notes
record tool installation and earlier results; the reviewer did not repeat
installation or witness the original installation commands. Hosted GitHub
Actions and Raspberry Pi execution were not run and are not separately
required by the recorded review baseline.

## Test Results

Clean for the revised requirements. The reviewer observed the new
database-path, import-style, and symlink-loop tests fail before their fixes,
then pass. The blank-name and invalid-frost constraint tests now provide valid
values for other required columns. The symlink alias and loop cases simulate
path resolution; they do not claim a native Windows symlink was created.

## Acceptance Evidence

| Requirement (`spec.md`) | Reviewer procedure and actual result | Outcome |
| --- | --- | --- |
| 9-10: layout, Python requirement, pytest/Ruff configuration | Inspected project layout and `pyproject.toml`; ran Python 3.11.9 and all configured checks. | **Pass** |
| 11: ignores and example | Inspected `.gitignore` and `.env.example`; executed four `git check-ignore` cases. | **Pass** |
| 12-13: pins and venv instructions | Inspected pins and recorded instructions; actual existing environment ran the pinned tools. Original installation commands were not witnessed. | **Pass** for pins and usable environment; original installation history **not verified**. |
| 14: configuration and `.env` protection | Configuration and bootstrap tests reject missing, blank, directory, transient, and `.env` paths; alias resolution is simulated in tests. | **Pass** |
| 15-16: bootstrap and single-process scope | Sequential initialization and preservation tests passed; concurrent failure and successful retry with preserved data were actually reproduced under the revised scope. | **Pass** |
| 17-23: schema, versions, repository, constraints, tests | Inspected implementation and ran the full suite, including corrected constraints and newer-schema handling. | **Pass** |
| 24: Gitleaks hook and staged scan | Inspected pinned configuration and installed hook; isolated-index scan and actual commit hooks passed. | **Pass** |
| 25: push/PR workflow and exact action pins | Inspected `.github/workflows/security.yml`; hosted workflow operation was not executed. | **Pass** for configuration; hosted execution **not verified**. |
| 26: strict direct-dependency audit | Ran the recorded command; no known vulnerabilities in direct pins. | **Pass** |

## Design/Platform Evidence

Not applicable: `spec.md:45-55` defines a backend-only track without a web
or native UI. No runtime accessibility or visual-compliance claim is made.

## Closure

User approval was received and the final required baseline passed. The
historical process deviation and unavailable, non-baseline Pylint check
remain documented above. Architecture documentation has five linked nodes;
the diagram and cited paths passed a structural check. Mermaid was not
rendered because `mmdc` is unavailable.
