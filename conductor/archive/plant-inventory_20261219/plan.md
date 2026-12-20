# Implementation Plan

## Phase 1: Data foundation [checkpoint: 34149a8]
- [x] Task: Update the fresh SQLite schema and reject incompatible databases without modifying them [backend-logic] 07f6c8d
- [x] Task: Implement type validation, normalized uniqueness, and similar-name matching [backend-logic] 33cb435
- [x] Task: Implement transactional inventory, watering history, and confirmed deletion operations [backend-logic] 34149a8

## Phase 2: Command behavior [checkpoint: f0731e7]
- [x] Task: Implement and test Discord-independent command flows, confirmations, permissions, and response formatting [backend-logic] f0731e7

## Phase 3: Discord integration [checkpoint: 6c074d7]
- [x] Task: Add bot configuration and startup, dependency, and operating documentation [backend-logic] a7baf14
- [x] Task: Wire slash commands, autocomplete, forms, and confirmations; update product and architecture documentation [host-integration] 6c074d7

## Phase 4: Live Discord verification [manual-checkpoint] [checkpoint: cf47d19]
- [x] Task: Exercise and document the approved Discord flows in the private channel [e2e-flow] cf47d19

## Review Fixes
- [x] Task: Bind edit and removal actions to the selected record snapshot and prevent record-ID reuse [backend-logic] 8d3d4e8
- [x] Task: Bound similar-name warnings and clean up expired confirmations [backend-logic] 567d23e
- [x] Task: Return safe Discord adapter lookup failures without retrying inventory reads [host-integration] 03abe6f
- [x] Task: Support environment-only launcher configuration and correct startup documentation [backend-logic] 2006590
- [x] Task: Record the selected Discord library in the technology stack [host-integration] 69bbfa3
- [x] Task: Record both live watering date results and defer the mobile list-readability criterion [host-integration] 47cc43c
