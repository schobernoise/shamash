---
tags:
title: Planet.surface_temperature (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The planet's equilibrium surface temperature, in kelvin, at
**(perihelion, aphelion)** — the hottest and coldest points of the year,
not a single average. Earth: roughly (293, 285) K, averaging close to the
real ~288 K.

## How it's computed

1. `main_star_apparent_brightness` gives the flux received from the
   parent star at perihelion and aphelion.
2. Each is run through a
   [planetary equilibrium temperature](https://en.wikipedia.org/wiki/Planetary_equilibrium_temperature)
   formula — see `Planet.greenhouse_effect` for the exact expression.

See `Planet.greenhouse_effect` for why lower values there mean a *warmer*
result — this property is the most direct place that shows up. Requires
the planet's orbital characteristics (`parent_orbit`) to be set; the
underlying flux calculation can't run without them.
