---
tags:
title: Orbit.semi_major_axis
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The average orbital distance from the parent body. An `Orbit` is used in
two contexts — a planet around a star, or a moon around a planet — and
this field exports in whichever unit reads naturally for that context:
**ASol** (solar-radius-relative AU) around a star, **km** around a planet.
Earth's orbit: 1 AU. Our Moon's orbit: 384,400 km.

## Constraints, from the original spreadsheet

- Around a star: must orbit beyond the star's Roche/inner limit, and
  ideally within its `habitable_zone` for an Earth-like world.
- Around a planet: should fall between the planet's Roche limit (too
  close and tides tear the moon apart) and its Hill sphere (too far and
  it's no longer gravitationally bound) — with multiple major moons
  spaced at least ~10 planetary radii apart.

## How it's used here

Feeds `perihelion_distance`/`aphelion_distance` (together with
`eccentricity`), which everything downstream — `apparent_size`,
`apparent_brightness`, `surface_temperature`, tidal forces — is built on.
