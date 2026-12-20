# Discord Plant-Type Inventory Design

## Audience and direction

Household members manage their shared garden in one configured private Discord
channel, primarily using Discord on phones. The approved direction is guided
forms: slash commands select the action and plant type, while add and edit use
forms for the care details. This is Discord interaction design, not a web or
native application. Follow the shared
[product guidelines](../../product-guidelines.md).

## Flow and interaction

- `/plant add` accepts a type name with suggestions, then opens a form for
  count, watering interval, last-watered date, and frost sensitivity.
- `/plant edit` selects an existing type with autocomplete and opens a
  prefilled form. Changes affect the shared profile for that type.
- `/plant list` shows types, counts, and care data. Explain how to add a type
  when the inventory is empty; split long output into readable messages.
- `/plant remove` selects a type and asks for confirmation naming it and
  warning that linked watering history will also be deleted.
- `/plant water` selects a type and accepts an optional last-watered date.
  Omitting the date uses the server's local date. The shared confirmation names
  the type and recorded date. Editing a date is a correction and does not
  create a history entry.
- Exact normalized duplicate names are rejected. Similar names trigger a
  shared warning and explicit create/save or cancel confirmation, including
  when a type is renamed.
- Only the initiator can confirm. Cancellation, expiry, or restart without
  confirmation makes no change.

## Content, states, and constraints

A type has a positive count, one shared care profile, and no zone. Creation
requires type, count, watering interval, and last-watered date; frost
sensitivity defaults to false. Date input uses `YYYY-MM-DD`, and future dates
are rejected.

Share normal results, lists, warnings, and errors in the configured channel.
Outside-channel rejection reveals no inventory. Give actionable error and
recovery guidance for invalid input, missing types, storage errors, denied
permissions, and expired confirmations. Use plain labels and messages that do
not rely on color alone. Use Discord's own adaptive controls; no separate
visual layout or native navigation is introduced.

### Known limitation deferred by user approval

The `/plant list` output is difficult to read in Discord's phone clients. The
user explicitly approved deferring phone visual-readability work to a future
track. This remains an observed limitation, not a passing design check or an
acceptance criterion for this track. Keep the behavior documented for a future
list-presentation follow-up.

## Verification evidence

Isolated automated tests must cover command behavior independently of Discord
wiring. A live test in the configured private Discord channel must exercise
commands, forms, autocomplete, confirmation, errors, and channel restrictions.
Record actual results and mark unavailable live access as not verified. The
track's [specification](./spec.md) is the requirements authority.
