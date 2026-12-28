---
tags:
title: Moon.stable (computed)
cover:
draft: false
updated: 2026-12-28T21:00:00
ai-written: true
---
Whether the moon stays where it is: at `perihelion_distance` it clears the
planet's surface (the planet's radius plus its own), and `aphelion_distance`
stays inside [[moon-outer_moon_zone|outer_moon_zone]].

It is the pass/fail check the `orbital_stability` habitability factor is
built on. `False` vetoes `habitability` to 0.0 outright, the same way
`atmosphere_present` does for a Planet.

A moon inside the Roche limit, [[moon-inner_moon_zone|inner_moon_zone]], still
counts as stable: a small solid one can hold together there, as Phobos does.
The Foundation page of the moon says so.
