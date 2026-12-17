---
tags:
title: Planet.density
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The planet's average density, in kg/m³. Earth = 5514 kg/m³ (5.514 g/cm³).
Silicate rock is roughly 3000 kg/m³; iron is roughly 8000 kg/m³ — a
planet's bulk density sits somewhere between those depending on how much
of it is core versus mantle.

## An input here, unlike the original spreadsheet

In the spreadsheet, density is *computed* from a separately-input radius
and mass. Here it runs the other way: **density is the input, and `radius`
is derived from it** (together with `mass`, via
`sphere_radius_from_mass_density`). This is the more physically natural
direction — density is a material property you choose, radius is what
falls out of choosing a mass and a density — but it means a value copied
straight from a real planet's *computed* density in the spreadsheet is
exactly what belongs here too; nothing else needs to change.
