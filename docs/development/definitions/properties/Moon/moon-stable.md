---
tags:
title: Moon.stable (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Whether the orbit's `aphelion_distance` stays inside `outer_moon_zone` —
the pass/fail check the `orbital_stability` habitability factor is built
on. `False` vetoes `habitability` to 0.0 outright, the same way
`atmosphere_present` does for a Planet.
