---
tags:
title: Settings.default_moon_orbit_slots
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
How many candidate orbit slots `planet_orbit_generator`/
`star_orbit_generator` create at once when generating a resonance-spaced
series of orbits around a body. Default: **4**.

This has no direct equivalent in the original spreadsheet — it's specific
to this app's orbit-generation tooling, not a physical property of any
one world.

## How it's used here

Only consulted by the bulk orbit generators, not by the single-orbit
creation flow (the "+ Orbit" button in the web UI, or
`CelestialService.create_single_orbit`) — that one always creates exactly
one orbit at a time, with its own collision handling.
