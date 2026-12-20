# Garden

Garden provides a shared Discord inventory for plant types, counts, and care
settings. It stores data in SQLite and keeps the standalone database bootstrap
available for setup and maintenance.

## Requirements and installation

Use Python 3.11 or newer. Create a repository-local virtual environment and
install the project and its Discord bot dependency from the repository root.
On Windows:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install .
```

On Raspberry Pi OS or another POSIX system:

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install .
```

For development, install the separate checks from `requirements-dev.txt` using
the same virtual-environment interpreter.

## Configuration

Set these variables in the bot process environment:

| Variable | Purpose |
| --- | --- |
| `GARDEN_DATABASE_PATH` | Persistent SQLite database file path |
| `DISCORD_BOT_TOKEN` | Secret token for the Discord application |
| `DISCORD_GUILD_ID` | The one server where the bot registers commands |
| `DISCORD_CHANNEL_ID` | The private channel where commands are allowed |

Create a bot application in the Discord Developer Portal and copy its token
into a secret manager or the service environment. Never commit or log the
token. Enable Developer Mode in Discord to copy the server and channel IDs.
Install the application in the server with the `bot` and
`applications.commands` OAuth2 scopes, then grant it access to the configured
private channel. Keep that channel private to the household.

`.env.example` lists the required variable names. The `garden.bot` module reads
settings from its process environment. The launcher uses a complete process
environment as-is; if required settings are missing, it loads `.env` from this
checkout or the primary checkout. Pass `--env-file <path>` to select another
file. Existing process variables take precedence over file values.

Example PowerShell setup:

```powershell
$env:GARDEN_DATABASE_PATH = "C:\garden\data\garden.db"
$env:DISCORD_BOT_TOKEN = "<bot-token>"
$env:DISCORD_GUILD_ID = "<server-id>"
$env:DISCORD_CHANNEL_ID = "<private-channel-id>"
```

## Start and operate the bot

Run the launcher from the repository root. It validates configuration,
initializes the database, and starts the bot without printing environment
values. On Windows:

```powershell
.venv\Scripts\python.exe scripts\start_garden.py
```

On Raspberry Pi OS or another POSIX system:

```sh
.venv/bin/python scripts/start_garden.py
```

To validate configuration without initializing the database or connecting to
Discord:

```powershell
.venv\Scripts\python.exe scripts\start_garden.py --validate-only
```

On POSIX:

```sh
.venv/bin/python scripts/start_garden.py --validate-only
```

The individual commands remain available: `python -m garden.bootstrap`
initializes the database, and `python -m garden.bot` starts the bot when the
required variables are already set in the process environment.

The bot registers its slash commands for the configured server at startup and
processes inventory commands only in the configured private channel. Keep the
process running while the bot is in use. The separate `garden.bootstrap`
command remains available and does not require Discord credentials.

The approved commands are `/plant add`, `/plant edit`, `/plant list`,
`/plant remove`, and `/plant water`. Add and edit use guided forms. Similar
names and removal require an explicit confirmation; only the person who
started a confirmation can complete it.

## Known limitation

The `/plant list` output is difficult to read in Discord's phone clients. This
is an unresolved visual-readability issue intentionally deferred to a future
follow-up; it is not represented as fixed by the current track.
