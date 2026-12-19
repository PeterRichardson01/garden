# Garden

Garden provides a shared Discord inventory for plant types, counts, and care
settings. It stores data in SQLite and keeps the standalone database bootstrap
available for setup and maintenance.

## Requirements and installation

Use Python 3.11 or newer. Install the project and its Discord bot dependency
from the repository root:

```text
python -m pip install .
```

For development, install the separate checks from `requirements-dev.txt`.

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

`.env.example` lists the required variable names; the application does not
load `.env` files automatically. Supply the variables through your shell or
process manager instead.

Example PowerShell setup:

```powershell
$env:GARDEN_DATABASE_PATH = "C:\garden\data\garden.db"
$env:DISCORD_BOT_TOKEN = "<bot-token>"
$env:DISCORD_GUILD_ID = "<server-id>"
$env:DISCORD_CHANNEL_ID = "<private-channel-id>"
```

## Start and operate the bot

The launcher loads `.env` from the current checkout or the primary checkout,
validates configuration, initializes the database, and starts the bot. It
does not print environment values. From the track worktree on Windows:

```powershell
..\..\.venv\Scripts\python.exe scripts\start_garden.py
```

To validate configuration without initializing the database or connecting to
Discord:

```powershell
..\..\.venv\Scripts\python.exe scripts\start_garden.py --validate-only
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
