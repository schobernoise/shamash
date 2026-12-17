---
tags:
title: Atmosphere.temperature (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
At **(perihelion, aphelion)**: just the parent body's
`surface_temperature`, resolved here. Equilibrium temperature depends on
the parent's received flux, albedo and greenhouse effect, and since round C
the greenhouse effect is computed from this atmosphere: its pressure and its
water vapour and CO₂ shares (`infrared_optical_depth`). The physics lives on
`Planet.surface_temperature` and this property only looks it up.

Raises `AttributeError` if the parent is a Moon, since a Moon has no
`surface_temperature` to resolve (no `greenhouse_effect`). See
`parent_moon_or_planet`.
