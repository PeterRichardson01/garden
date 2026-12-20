# Garden Weather & Action Alerter

## Overview

Garden Weather & Action Alerter is a lightweight, headless service for a Raspberry Pi that helps a shared household care for one garden. It combines public weather forecasts with plant inventory and watering history stored locally in SQLite, then communicates through a private Discord channel.

## Vision

Make reliable garden care easier for a household by turning weather conditions and plant-care schedules into timely, clear actions—without a custom mobile or web application. The service should run autonomously, recover cleanly from interruptions, and avoid unnecessary notification noise.

## Target Users

A shared household that collectively manages a personal garden and uses Discord on their existing iOS or Android devices to receive alerts, view plants, and record watering.

## Core Value

Deliver actionable, low-noise Discord alerts for frost risk, anticipated rain,
and watering needs. Household members can manage a shared inventory by plant
type and count, then record watering for a type directly from Discord. The
inventory does not model zones or individual plants.

## Version 1 Scope

The Discord inventory interface provides `/plant add`, `/plant edit`,
`/plant list`, `/plant remove`, and `/plant water`. Each inventory record is a
plant type with a shared count and care profile; watering history is scoped to
a type or the whole garden, not to a zone.

See the [Version 1 Project Description](./description_v1.md) for the detailed capabilities and system architecture.
