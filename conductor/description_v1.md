# Project Description: Garden Weather & Action Alerter (v1)

## Overview
This v1 system is a lightweight, headless gardening assistant running on a **Raspberry Pi**. It periodically pulls current conditions and multi-day forecasts from a **public weather API** (such as Open-Meteo or NOAA/NWS), tracks a basic plant inventory and watering timestamps, evaluates weather- and schedule-driven rules, and communicates with **iOS and Android** users through a **Discord bot**.

Users interact with the system entirely inside a shared private Discord channel—receiving actionable alerts (such as frost warnings or watering reminders) and sending updates back to the bot to manage which plants are in the garden and when they were last watered.

---

## Core v1 Capabilities
* **Automated Weather Monitoring:** Periodically queries a public weather API for the garden's coordinates to retrieve temperature, precipitation probability/volume, and severe weather indicators.
* **Interactive Plant Inventory Management (via Discord):** Users can add, remove, or list the plants currently in the garden (along with basic attributes such as frost sensitivity or watering cadence) using Discord bot commands.
* **Two-Way Watering Updates (via Discord):** Users can log when specific plants or the whole garden have been watered—either by clicking a **"Mark Watered"** button attached to an alert or by running a slash command (e.g., `/watered`).
* **Smart Alerting & Deduplication:** Combines forecast data with each plant's last-watered timestamp and care profile to send timely alerts while enforcing cooldown windows so users are not spammed with duplicate reminders.

---

## Intentionally Deferred from v1 (Future Scope)
* Physical outdoor sensors (soil moisture probes, local weather hardware)
* Dedicated native Android/iOS mobile apps or a custom web frontend
* Detailed multi-year care journals, photo logs, or complex automated irrigation control

---

## System Architecture

### 1. Runtime & Process Supervision (Raspberry Pi)
* Runs on Raspberry Pi OS (64-bit) as a single Python service (using `discord.py` with an async background scheduler) managed by `systemd` or Docker Compose with `Restart=always` for automatic recovery after reboots or brief network drops.

### 2. Local Persistence (SQLite)
A lightweight local SQLite database stores state across restarts:
* **`plants`:** Plant name, optional zone/bed label, care profile/thresholds (e.g., frost-sensitive flag, target watering interval), and `last_watered_at` timestamp.
* **`watering_logs`:** History of watering events recorded from Discord interactions.
* **`alert_state`:** Timestamps and condition keys for sent alerts to enforce cooldown windows and prevent duplicate notifications.
* **`weather_cache`:** Latest fetched forecast payload to avoid redundant API calls.

### 3. Weather Poller
* Executes every 30–60 minutes, querying the configured public weather API for local hourly and daily forecasts and updating `weather_cache`.

### 4. Rule & Alert Engine
* Evaluates cached weather data alongside the `plants` table on a regular schedule:
  * **Frost / Freeze Risk:** Alerts when forecast temperatures drop near or below freezing, highlighting frost-sensitive plants in the inventory.
  * **Watering Needed:** Alerts when a plant's elapsed time since `last_watered_at` exceeds its target window and no significant rain is forecast.
  * **Rain Advisory:** Notifies users when substantial rain is expected so manual watering can be skipped.

### 5. Discord Bot Interface (Outbound Alerts & Inbound Updates)
* Connects outbound to Discord's Gateway (requiring no open inbound firewall ports or port-forwarding on the home router).
* **Outbound Messages:** Posts clear, actionable alerts to a private Discord channel visible on both iOS and Android devices, attaching interactive buttons (such as **Mark Watered**) where appropriate.
* **Inbound Commands & Interactions:**
  * `/plant add` — Add a new plant (and optional zone/sensitivity settings) to the garden inventory.
  * `/plant remove` — Remove a plant from the inventory.
  * `/plant list` — View current plants, care settings, and when each was last watered.
  * `/watered` (plus interactive **Mark Watered** alert buttons) — Update `last_watered_at` for a specific plant, zone, or all plants and reset active watering alert cooldowns.

---

## Data Flow Diagram

```text
[Public Weather API] ──(HTTPS GET)──► [Raspberry Pi Python Service]
                                          ├─► Weather Poller & Rule Engine
                                          ├─► SQLite DB (plants, watering_logs, alert_state)
                                          └─► Discord Bot (Outbound Gateway)
                                                  │
                                       (Alerts & Interactive Buttons)
                                                  │
                                                  ▼
                                    [Private Discord Channel]
                                     ├─► iOS Phone (Discord App)
                                     └─► Android Phone (Discord App)
                                                  │
                                   (Slash Commands & Button Clicks:
                                    /plant add|remove|list, /watered)
                                                  │
                                                  ▼
                                    [Updates SQLite Inventory & Timestamps]
