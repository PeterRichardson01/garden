# Architecture Overview

This overview links the implemented application components and their dependencies.

## Read in this order

1. [Discord bot](components/discord-bot.md)
2. [Command flows](components/discord-bot.md#command-flows)
3. [Bootstrap](components/bootstrap.md)
4. [Configuration](components/configuration.md)
5. [Persistence](components/persistence.md)
6. [Verification](components/verification.md)
7. [Security gates](components/security.md)

```mermaid
flowchart TD
    bot["Discord adapter"] --> configuration["Configuration"]
    bot --> flows["Discord-independent command flows"]
    flows --> inventory["Plant-type inventory"]
    inventory --> persistence["Persistence"]
    bootstrap["Database bootstrap"] --> configuration
    bootstrap --> persistence
    verification["Verification"] --> bootstrap
    verification --> configuration
    verification --> persistence
    security["Security gates"]
    click bot "./components/discord-bot.md"
    click flows "./components/discord-bot.md#command-flows"
    click inventory "./components/discord-bot.md#inventory-operations"
    click bootstrap "./components/bootstrap.md"
    click configuration "./components/configuration.md"
    click persistence "./components/persistence.md"
    click verification "./components/verification.md"
    click security "./components/security.md"
```
