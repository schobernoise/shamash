---
tags:
title: Moon.months_per_year (computed)
cover:
draft: false
updated: 2026-12-28T21:00:00
ai-written: true
---
How many months fit in the planet's year, counting a month as new moon to
new moon: the synodic month, the one a calendar on the planet would follow.

## How it's computed

The synodic month is the time the moon takes to return to the same place
relative to the star, as seen from its planet:

$$
\frac{1}{T_{\mathrm{syn}}} = \frac{1}{T_{\mathrm{moon}}} - \frac{1}{T_{\mathrm{year}}}, \qquad
\text{months per year} = \frac{T_{\mathrm{year}}}{T_{\mathrm{syn}}}
$$

with this moon's orbital period, and the planet's around the star, both from
`Orbit.orbital_period`. A moon that orbits backwards (`inclination` above 90°)
counts with a negative period and so has more months: our Moon on such an
orbit would have 14.31.

The seed world's Moon reads 12.31, against a real 12.37. The gap comes from
`Orbit.orbital_period`, which uses only the central body's mass. Leaving out
the Moon's own 1.2% of Earth's mass makes its month 27.45 days instead of
27.32.
