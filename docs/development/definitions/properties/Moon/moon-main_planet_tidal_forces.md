---
tags:
title: Moon.main_planet_tidal_forces (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
[Tidal force](https://en.wikipedia.org/wiki/Tidal_force) gradient this
moon experiences from the parent planet, at **(min, max)** — the same
formula as `tidal_force`, evaluated at aphelion (min) and perihelion
(max) instead of one representative distance. Its max value is what
`Planet.max_total_tidal_forces` sums across every moon of that planet.
