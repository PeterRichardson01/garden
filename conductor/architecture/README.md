# Architecture Overview

This overview links the implemented foundation components and their dependencies.

## Read in this order

1. [Bootstrap](components/bootstrap.md)
2. [Configuration](components/configuration.md)
3. [Persistence](components/persistence.md)
4. [Verification](components/verification.md)
5. [Security gates](components/security.md)

```mermaid
flowchart TD
    bootstrap["Bootstrap"] --> configuration["Configuration"]
    bootstrap --> persistence["Persistence"]
    verification["Verification"] --> bootstrap
    verification --> configuration
    verification --> persistence
    security["Security gates"]
    click bootstrap "./components/bootstrap.md"
    click configuration "./components/configuration.md"
    click persistence "./components/persistence.md"
    click verification "./components/verification.md"
    click security "./components/security.md"
```
