---
tags:
title: Moon.stable (computed)
cover:
draft: false
updated: 2026-12-11T19:36:42
---
Whether the orbit's `aphelion_distance` stays inside `outer_moon_zone` —
the pass/fail check the `orbital_stability` habitability factor is built
on. `False` vetoes `habitability` to 0.0 outright, the same way
`atmosphere_present` does for a Planet.
