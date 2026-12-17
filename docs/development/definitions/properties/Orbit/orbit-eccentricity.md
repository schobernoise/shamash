---
tags:
title: Orbit.eccentricity
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
How elliptical the [orbit](https://en.wikipedia.org/wiki/Orbital_eccentricity)
is, on a scale of 0 to 1:

- **0** = a perfect circle.
- **close to 1** = a highly elongated ellipse (1 itself is a parabola —
  not a closed orbit at all).

Earth's orbital eccentricity: **0.0167**. Our Moon's: **0.055**. Major
moons especially should generally have very low eccentricities, or their
distance from the planet swings enough to threaten tidal stability.

## How it's used here

Sets `perihelion_distance`/`aphelion_distance` around `semi_major_axis`,
which is why every temperature/brightness/tidal-force property computed
from an orbit comes back as a **(perihelion, aphelion)** pair rather than
a single number — a circular orbit (eccentricity 0) makes the two equal.
