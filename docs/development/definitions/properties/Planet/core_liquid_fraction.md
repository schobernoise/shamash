---
tags:
title: Planet.core_liquid_fraction
cover:
draft:
updated: 2026-12-11T19:36:42
---
The percentage of the core that is liquid and convecting. Earth ≈ **96%**.

This is the field that separates a live dynamo from a dead one. A frozen
core (0%) drives `magnetic_moment` to zero, and with it the surface field
and `Magnetosphere.shielded` — the magnetopause collapses inside the
planet's own radius and the stellar wind strikes the atmosphere directly.
That is the Venus/Mars case, and it falls out of this number rather than
out of any fudge factor.

## Optional by design

Like `core_mass_fraction` and `core_density`, this is optional: a planet
that doesn't model a core is still valid, and only the magnetic chain
needs it. See [[development/definitions/properties/Planet/core_mass_fraction|core_mass_fraction]].

## How it's used here

Passed (as a 0-1 fraction) to `magnetism.dynamo_magnetic_moment`, a
Busse-type scaling on core density, rotation rate and core radius,
calibrated against Earth: 7.48×10²² A·m² against a real 7.75×10²², giving
a 28.9 µT equatorial surface field against a real 31 µT.
