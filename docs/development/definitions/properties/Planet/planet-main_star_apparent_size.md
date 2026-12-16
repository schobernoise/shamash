---
tags:
title: Planet.main_star_apparent_size (computed)
cover:
draft: false
updated: 2026-12-11T19:36:42
---
How big the parent star appears in the sky, at **(perihelion,
aphelion)** — the zero-arg wrapper around `Star.apparent_size` for this
planet's own orbit. Exists because `Star.apparent_size(observer_id)`
takes an argument and therefore can't be exported directly;
`iter_computed_properties` only walks zero-arg properties.
