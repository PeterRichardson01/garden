# Implementation Plan

## Phase 1: Data foundation [checkpoint: 34149a8]
- [x] Task: Update the fresh SQLite schema and reject incompatible databases without modifying them [backend-logic] 07f6c8d
- [x] Task: Implement type validation, normalized uniqueness, and similar-name matching [backend-logic] 33cb435
- [x] Task: Implement transactional inventory, watering history, and confirmed deletion operations [backend-logic] 34149a8

## Phase 2: Command behavior [checkpoint: f0731e7]
- [x] Task: Implement and test Discord-independent command flows, confirmations, permissions, and response formatting [backend-logic] f0731e7

## Phase 3: Discord integration [checkpoint: 6c074d7]
- [x] Task: Add bot configuration and startup, dependency, and operating documentation [backend-logic] a7baf14
- [x] Task: Wire slash commands, autocomplete, forms, and confirmations; update product and architecture documentation [host-integration] 4d570f0

## Phase 4: Live Discord verification [manual-checkpoint]
- [~] Task: Exercise and document the approved Discord flows in the private channel [e2e-flow]
  - Blocked: The private-channel live test has not run; the current process lacks the four required settings. `scripts/start_garden.py` can load them from `.env`, but live behavior remains unverified.
