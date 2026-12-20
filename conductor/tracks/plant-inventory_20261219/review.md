# Review: Discord plant-type inventory

**Outcome: Ready for approval-gated closure.** Code findings were fixed. The
phone-list readability criterion was explicitly revised by the user and
deferred to a future track; the reported failure remains documented as a known
limitation. This review used the track worktree on branch
`track/plant-inventory_20261219` and compared the working tree with
`ed3a591b05d7edc429412173945d103f99e19fd4`.

## Plan Compliance

- Clean. Every planned task and the appended Review Fixes task is marked
  complete in `conductor/tracks/plant-inventory_20261219/plan.md`.
- The command-flow task now points to its implementation commit `f0731e7`;
  the Discord integration task points to `6c074d7`, per
  `conductor/workflow.md:77-98`.
- Review-fix task commits and their plan-update commits are recorded as pairs:
  `8d3d4e8` / `5451406`, `567d23e` / `faab950`, `03abe6f` / `7d840f8`,
  `2006590` / `36d3812`, `69bbfa3` / `95c41af`, and
  `47cc43c` / `3e9bfd9`.
- Closure registry state is `[x]` under `## Active`; metadata status is
  `complete`. The selected worktree and branch remain
  `C:\Users\peter\Documents\Personal_Apps\garden\.worktrees\plant-inventory_20261219`
  / `track/plant-inventory_20261219`.
- The user explicitly approved revising the phone-readability criterion for
  `/plant list` out of this track's acceptance scope. The limitation is
  recorded in the specification, design brief, live-verification record, and
  README; it is not represented as fixed or passing.
- Architecture component pages were synchronized for configuration,
  persistence, and Discord flows. The overview diagram's components and edges
  did not change. `mmdc` was unavailable; structural validation found eight
  declared nodes, valid dependency references, and existing linked component
  pages. The diagram was not rendered. Documentation commit: `0ac89c1`.
- The live Discord result remains user-reported in
  `conductor/tracks/plant-inventory_20261219/live-verification.md:5-22`;
  this reviewing agent did not connect to Discord. Criterion-level evidence
  and the remaining device/accessibility status are recorded below.

## Code Quality

- Clean after fixes. The stale-removal regression is covered by
  `tests/test_command_flows.py:356-374`; `garden/persistence.py:126` uses
  `AUTOINCREMENT`, and `garden/inventory.py:393-395` compares the pending
  record snapshot before deletion. Edit forms pass the original snapshot at
  `garden/discord_app.py:475`; `garden/inventory.py:196-199` rejects stale
  edits rather than overwriting newer data.
- Similar-name prompts cap the displayed match list at
  `garden/command_flows.py:15,472-476`; the 30-match regression passes in
  `tests/test_command_flows.py:482-505`. Expired state is discarded by
  `garden/command_flows.py:440-452` and the Discord timeout callback at
  `garden/discord_app.py:527-530`.
- Lookup failures return one generic retry response at
  `garden/discord_app.py:607-612`, without retrying a read. Four adapter paths
  are covered by `tests/test_discord_app.py:76-115`.
- The above fixes were committed as `8d3d4e8`, `567d23e`, and `03abe6f`.

## Style/Guidelines

- Clean. The test interaction helpers now have docstrings consistent with
  `conductor/code_styleguides/python.md:31-34`
  (`tests/test_discord_app.py:19-65,337-353`).
- The launcher accepts a complete process environment without requiring `.env`
  (`scripts/start_garden.py:47-56`) and the README now shows repository-local
  Windows and POSIX virtual-environment commands (`README.md:7-30,55-88`).
- The correction documentation was included in `03abe6f` and `2006590`.

## Security

Clean for the requested static diff scan: no hardcoded credentials or PII in
the changed tracked files were identified; SQL values use parameters, the
launcher uses argument arrays rather than a shell, and Discord responses
explicitly disable mentions. This is not a comprehensive security audit.

## Verification Baseline

All commands below were run from the track-worktree repository root. Its
`.venv` is absent, so the primary checkout interpreter was used as required by
`conductor/workflow.md:31-39`; the scope remains the track's files.

| Check and exact command | Scope / timing | Outcome |
| --- | --- | --- |
| `..\..\.venv\Scripts\python.exe -m ruff format --check .` | Track worktree root / entire project; required task/phase and review timing | **pass** — 47 files already formatted |
| `..\..\.venv\Scripts\python.exe -m ruff check .` | Track worktree root / entire project; required task/phase and review timing | **pass** — all checks passed |
| `..\..\.venv\Scripts\python.exe -m pytest` | Track worktree root / entire project; required task, phase, and review timing | **pass** — 119 passed; one `audioop` deprecation warning |
| `..\..\.venv\Scripts\python.exe -m pip_audit --strict --no-deps -r requirements-dev.txt` | Track worktree root / pinned direct development requirements; required task, phase, and review timing | **pass** — no known vulnerabilities; audit excludes transitive dependencies and pins are not hash-locked |
| Installed pre-commit hook, configured as Gitleaks v8.30.1 (`.pre-commit-config.yaml:1-5`); explicit commands: `..\..\.venv\Scripts\python.exe -m pre_commit run --files garden/persistence.py garden/inventory.py garden/command_flows.py garden/discord_app.py tests/test_command_flows.py tests/test_discord_app.py tests/test_persistence.py`; `..\..\.venv\Scripts\python.exe -m pre_commit run --files garden/command_flows.py garden/discord_app.py tests/test_command_flows.py`; `..\..\.venv\Scripts\python.exe -m pre_commit run --files garden/discord_app.py tests/test_discord_app.py`; `..\..\.venv\Scripts\python.exe -m pre_commit run --files scripts/start_garden.py tests/test_start_garden.py README.md conductor/architecture/components/discord-bot.md`; `..\..\.venv\Scripts\python.exe -m pre_commit run --files conductor/tech-stack.md`; `..\..\.venv\Scripts\python.exe -m pre_commit run --files README.md conductor/tracks/plant-inventory_20261219/spec.md conductor/tracks/plant-inventory_20261219/design.md conductor/tracks/plant-inventory_20261219/live-verification.md`; `..\..\.venv\Scripts\python.exe -m pre_commit run --files conductor/architecture/components/configuration.md conductor/architecture/components/persistence.md conductor/architecture/components/discord-bot.md` | Staged review-fix code/docs content; required every commit | **pass** — secret scan passed on each review-fix code/docs commit; installed hook also passed on each plan-update commit |
| Separate type checking / compilation — no command configured | Project; track review | **deferred** — `conductor/tech-stack.md:37` records no separate type checker |

- An additional `..\..\.venv\Scripts\python.exe -m pre_commit run --all-files`
  invocation could not enumerate files: the installed Git reports unknown
  option `git ls-files --deduplicate`. This all-files invocation is not the
  required staged-content baseline check; the configured staged scans passed.
- The recorded audit covers only pinned direct development requirements, not
  `discord.py` or transitive dependencies. Hosted CI execution was not checked.
- Baseline was run by this review agent; no type checker or compiler is
  configured. The deferred entry is not a pass. No dependencies or settings
  were installed or changed during review.

## Test Results

- Clean for automated tests. The full suite passed: **119 passed**, one
  non-failing `audioop` deprecation warning. Exact command and scope are in
  Verification Baseline.
- Regression coverage now reproduces and prevents stale-ID deletion
  (`tests/test_command_flows.py:356-374`), overlong similarity warnings
  (`:482-505`), stale edit overwrite (`tests/test_discord_app.py:252-289`),
  and second-read lookup leakage (`:76-115`).
- The old failure reproductions were executed against in-memory SQLite;
  automated and static review are not live Discord or mobile-client tests.

## Design/Platform Evidence

This track delivers Discord commands and components, not a dedicated web,
iOS, or Android application. Web viewport and native app build/HIG checks are
**not applicable** to the deployed code scope. The reviewer did not connect to
Discord or inspect a device. The user reported that `/plant list` is difficult
to read on a phone and explicitly approved deferring that criterion to future
work.

Live results are **user-reported**, not review-agent executions:
`conductor/tracks/plant-inventory_20261219/live-verification.md:5-30` and the
phase note on `cf47d19`. The user also specifically reported that watering
with an explicit date and with the date omitted both worked. No device model,
viewport, or screen-reader test was recorded.

| Criterion | Procedure / platform and actual result | Outcome |
| --- | --- | --- |
| Add/edit forms, autocomplete, and five commands | `tests/test_discord_app.py` offline adapter suite passed on Windows; the user-reported private-channel test in `live-verification.md:9-16` reports these flows passed. Reviewing agent did not execute Discord. | **pass (user-reported live check; not reviewer-executed)** |
| Empty, complete, and split long inventory lists | Offline tests cover the actionable empty state and chunked output for 40 long names; user-reported live evidence says `/plant list` was exercised. | **pass (offline and user-reported live checks; not reviewer-executed)** |
| Watering selected/default date, history, and edit correction | Automated flow and inventory tests passed. User reports both explicit-date and omitted-date `/plant water` behavior work, and reports `/plant edit` was exercised. | **pass (user-reported live checks; not reviewer-executed)** |
| Duplicate rejection and similar-name create/save/cancel | Offline test suite passes, including 30 similar names with a bounded response; live checks were user-reported in `live-verification.md:13-14`. | **pass (user-reported live check; not reviewer-executed)** |
| Confirmed removal, initiator-only control, cancel/expiry/restart | Offline tests pass, including stale replacement protection and expiration; user reported removal confirmation passed. | **pass (user-reported live check; offline edge-case evidence)** |
| Invalid input, missing records, storage failures, and recovery | Offline command/adapter tests pass, including the new one-read safe-error regressions; user reported invalid-input and error-response flows. | **pass (user-reported live check; offline error-path evidence)** |
| Private-channel restriction and no data disclosure elsewhere | `tests/test_command_flows.py` authorization cases passed; the user-reported live record says outside-channel restriction passed. | **pass (user-reported live check; not reviewer-executed)** |
| User-generated mentions suppressed | `tests/test_discord_app.py:333-374` verifies explicit `AllowedMentions.none()` in the adapter. No live mention behavior was independently checked. | **pass (offline adapter check)** |
| Phone readability of `/plant list` | User reports an actual phone readability problem. User explicitly approved deferring this criterion; it is marked as a known limitation in `spec.md`, `design.md`, `live-verification.md`, and `README.md`. | **not applicable** to this track after explicit criterion revision; known failure deferred |
| VoiceOver/TalkBack or keyboard/screen-reader behavior | This track adds no native iOS/Android app or custom native controls; it uses Discord's built-in clients and controls. No claim is made about third-party client accessibility. | **not applicable** to this implementation scope |

No required criterion remains failed or unverified after the user's explicit
scope revision. The phone-list issue remains a known product limitation and
must be addressed by a future follow-up if phone readability is required.
This is not a claim of full accessibility compliance for Discord clients.
