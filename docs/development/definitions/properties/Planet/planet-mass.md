---
tags:
title: Planet.mass
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The planet's mass, in Earth masses (Earth = 1 M⊕ = 5.972×10²⁴ kg).

From the original spreadsheet: terrestrial planets should have masses
between roughly 0.1 and 10 M⊕; a habitable Earth-like planet should sit
closer to the middle of that range than the edges.

## How it's used here

Together with `density`, `mass` determines `radius` (via
`sphere_radius_from_mass_density`), which in turn feeds `gravity`,
`surface_gravity`, `escape_velocity`, and every tidal-force calculation.
If a core is modelled (`core_mass_fraction` etc.), `core_mass` is a
percentage of this value.
