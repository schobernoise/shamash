---
tags:
title: Orbit.true_anomaly (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Where the occupying body currently sits along its orbit, as an angle from
periapsis — the
[true anomaly](https://en.wikipedia.org/wiki/True_anomaly). **Not
implemented** — this needs solving
[Kepler's equation](https://en.wikipedia.org/wiki/Kepler%27s_equation) for
a specific moment in time, and this app tracks no current-time/epoch
concept anywhere.

Always raises `NotImplementedError`. Shown as unavailable with
`?diagnostics=true`, silently omitted from a normal export otherwise —
it's scaffolding for a feature not yet built, not a bug. This is also why
the Live View's orbit animations are captioned "sweep schematic": the
*rate* between orbits is real (from `orbital_period`), but no body's
actual position along its ellipse is.
