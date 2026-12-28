---
tags:
title: Moon.habitability_factors (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Every applicable habitability factor's individual score (0-1), by name —
what `habitability`'s geometric mean is built from. Most graded factors
are one of two shapes: a **band** (full marks inside a tolerable range,
Gaussian decay outside, floored at 0.01 so nothing but an explicit veto
reaches exactly zero) or a **ramp** (linear between a zero-point and a
one-point). A factor that doesn't apply to a Moon (there is no
`surface_temperature` factor here, since a Moon has no such property) is
left out entirely, not scored zero — only `orbital_stability` (built on
`stable`), `atmosphere_present` and `solid_surface` (0 from 10 Earth masses
on) can actually veto a Moon's score to
0.0.

- `habitable_zone` scores the distance of the circle that gets the orbit's mean
  light, $a(1-e^2)^{1/4}$. Outside the zone the score falls over about 12 % of
  the distance, the same for every star: Earth at Venus's distance gets 0.48 in
  all.
- `atmospheric_oxygen` scores the oxygen's partial pressure, its percentage
  times the pressure in atm: 15 to 25 scores in full.
