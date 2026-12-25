---
tags:
  - application-essentials
title: Settings
cover: "[[settings.webp]]"
draft: false
updated: 2026-12-25T21:00:00
ai-written: true
---
**Default values** are the simulation defaults the server uses when it creates orbits and moons, saved in its `config.yml` (in the app, `~/.config/shamash/`):

- [[setting-default_moon_orbit_slots|default moon orbit slots]]
- [[setting-default_laplace_resonance_ratio|default Laplace resonance ratio]]
- [[setting-default_first_moon_orbit_radius|default first moon orbit radius]]
- [[setting-keep_removed_snapshots|keep removed snapshots]]

**Save** writes them; **Revert** goes back to what is saved. 

**Application** settings are kept by the app on this computer:

- **Drop shadows** turns the raised and sunk shadows of cards and buttons on or off.
- **Verbose log** makes builds report every sub-step: the engine's debug lines and every line the algorithms print. Off, the Log shows what each step did, its warnings and its errors.
- **System notifications** show a finished build (succeeded or failed) and every error as a notification of the system while shamash is not in front. The first time it is turned on, the system or the browser asks to allow them.
- **Check for updates** (in the app only) asks Codeberg for the newest release at every start and shows a notice when there is one. Nothing is downloaded or installed. It is on until it is turned off.

![[settings.webp]]
