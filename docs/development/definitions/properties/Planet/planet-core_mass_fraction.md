---
tags:
title: Planet.core_mass_fraction
cover:
draft: false
updated: 2026-12-29T12:00:00
ai-written: true
---
The percentage of the planet's total mass held in its iron core. Earth ≈
**32.5%**.

From the original spreadsheet: for a habitable Earth-like planet, choose a
value close to Earth's, which is what lets the planet generate a
sufficiently protective magnetic field.

## Optional by design

This field, `core_density` and `core_liquid_fraction` are all optional. A
planet with no modelled core is still a perfectly good planet, and every
other property works without them — only the magnetic chain
(`core_mass`, `core_radius`, `mantle_density`, `magnetic_moment`, the
surface field strengths, and the whole `Magnetosphere` entity) needs them.
Leave them out and those properties report themselves as unavailable
rather than failing the world.

## In the drawing

The right pin in the core of the planet's Foundation drawing sets this value.
The core is drawn at its true share of the planet's radius, so its size also
follows `core_density` and the planet's `density`:

$$
\frac{R_{\text{core}}}{R} = \left(\frac{f}{100} \cdot \frac{\rho_{\text{planet}}}{\rho_{\text{core}}}\right)^{1/3}
$$

with $f$ the core mass fraction in percent: 0.55 for Earth. The pin stops at 0.95 of the radius or 70 %.

## How it's used here

`core_mass` = `mass × core_mass_fraction / 100`, which with `core_density`
gives `core_radius` (Earth: 3490 km against a real 3485 km), and from
there `mantle_density` — derived rather than input, so it doubles as a
sanity check: an implausible core shows up as an absurd mantle.
