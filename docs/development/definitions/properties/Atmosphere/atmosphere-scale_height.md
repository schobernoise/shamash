---
tags:
title: Atmosphere.scale_height (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The height over which pressure and density fall by a factor of *e*, for an
isothermal atmosphere at the surface temperature:

$$
H = \frac{R\,T}{M\,g}
$$

with $R$ the molar gas constant, $T$ the surface temperature (the
(perihelion, aphelion) pair from `temperature`), $M$ `atm_molar_mass` and
$g$ the parent body's `surface_gravity`. Earth: about 8.5 km. A heavier gas,
a colder surface or stronger gravity squeezes the air closer to the ground.

A real atmosphere is not isothermal — the troposphere cools with height —
so this is the scale at the surface, not a profile. A Blender scene draws
the visible atmosphere 12 scale heights deep.
