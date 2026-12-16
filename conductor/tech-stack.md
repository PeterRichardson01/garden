# Technology Stack

## Runtime and Language

- **Language:** Python (version not yet selected)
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

Python, `discord.py`, weather-provider, deployment choice, dependency manager, and test/lint/format tooling have not yet been selected or committed.

## Verification Commands

No executable verification configuration or commands were found in the repository. The following categories are deferred and not verified; they are not required until the Python version, dependency manager, and project tooling are selected and explicitly adopted.

| Category | Command | Working directory / scope | When | Status | Notes |
| --- | --- | --- | --- | --- | --- |
| Formatting | Not recorded | Repository root / project | Task | deferred | No formatter or configuration exists. Select a supported Python version and formatter, then approve installation and configuration. |
| Linting | Not recorded | Repository root / project | Task | deferred | No linter or configuration exists. Select the Python tooling and approve its adoption. |
| Type checking / compilation | Not recorded | Repository root / project | Task | deferred | No Python version, dependency environment, or type-checker configuration exists. |
| Tests | Not recorded | Repository root / project | Track review | deferred | No test framework, test files, or test command exists. Establish the dependency environment and test configuration first. |
