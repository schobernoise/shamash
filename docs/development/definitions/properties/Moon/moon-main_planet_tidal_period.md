---
tags:
title: Moon.main_planet_tidal_period (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Tidal period — the time between consecutive high tides:

$$
T_{\text{tide}} = \frac{T_{\text{day}} \cdot T_{\text{month}}}{2(T_{\text{month}} - T_{\text{day}})}
$$

from the parent planet's own `rotation_period` ($T_{\text{day}}$) and
this moon's `orbital_period` ($T_{\text{month}}$) — how often the
planet's tidal bulge sweeps past a fixed point on the spinning planet as
the moon orbits it. Same source as `main_planet_tidal_range`. Related to,
but distinct from, `main_planet_tidal_water_levels`-style tide-timing
questions the spreadsheet's "TIDES CALCULATOR" section covers, which this
app doesn't model directly.
