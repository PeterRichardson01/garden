# Discord Bot

## Purpose

Expose the shared plant-type inventory through slash commands in one configured
Discord server and private channel.

## Responsibilities

- `garden.bot` validates bot configuration, initializes the database, and
  manages the asynchronous client lifecycle.
- `scripts/start_garden.py` accepts complete process settings or loads a
  selected `.env` file before starting the bootstrap and bot processes.
- `garden.discord_app` registers `/plant add`, `/plant edit`, `/plant list`,
  `/plant remove`, and `/plant water` for the configured server.
- Add and edit use guided forms. Type selection uses autocomplete. Similar-name
  and removal actions use initiator-bound confirmation buttons.
- The adapter sends normal inventory responses in the configured channel,
  rejects other locations without inventory data, and disables Discord
  mention parsing on messages.
- Slash-command registration syncs to the configured server during startup.

## Command flows

`garden.command_flows.CommandFlows` contains Discord-independent command
behavior, channel authorization, response formatting, and in-memory
confirmation state. Confirmations expire after five minutes and do not survive
a process restart. The flow object checks the initiator, while the Discord view
provides the matching confirmation and cancellation controls. Expired actions
are discarded on view timeout and while new confirmations are created.
Similar-name prompts list at most ten matching types to stay within Discord's
message length limit.

## Inventory operations

`garden.inventory` validates fields and performs writes in immediate SQLite
transactions. Normalized names are rechecked under the write lock.
`garden.persistence` enables foreign keys; deleting a type cascades to its
linked watering history. Type-date corrections do not add history, while the
water command updates the type and inserts history atomically. Edit forms and
removal confirmations retain a selected type snapshot and fail safely if the
record changes before submission.

## Key interfaces

- `garden.bot.main()` is the `python -m garden.bot` entry point.
- `garden.discord_app.create_bot(config, connection)` creates the
  `discord.py` client.
- `garden.command_flows.CommandFlows` is the Discord-independent adapter API.
- `garden.inventory` owns persistent plant-type operations.

## Depends on / Used by

Depends on validated bot configuration, command flows, and SQLite persistence.
The bot requires a Discord token, one server ID, and one private channel ID.

## Code paths

- `garden/bot.py`
- `scripts/start_garden.py`
- `garden/discord_app.py`
- `garden/command_flows.py`
- `garden/inventory.py`
- `tests/test_bot.py`
- `tests/test_start_garden.py`
- `tests/test_command_flows.py`
- `tests/test_discord_app.py`

## Gotchas

- The runtime does not load `.env` files. Provide the token through the process
  environment or use the launcher, which can load a `.env` file; never log or
  commit it.
- Discord autocomplete is only a suggestion. The command and inventory layers
  validate selected values again.
- The process keeps confirmation state in memory. Restarting clears all
  pending actions without applying them.
