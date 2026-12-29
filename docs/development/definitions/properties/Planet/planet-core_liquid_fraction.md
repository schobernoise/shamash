---
tags:
title: Planet.core_liquid_fraction
cover:
draft: false
updated: 2026-12-29T12:00:00
ai-written: true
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
needs it. See [[planet-core_mass_fraction|core_mass_fraction]].

## In the drawing

The left pin in the core of the planet's Foundation drawing sets this value:
it moves the edge of the solid part. The drawing takes the percentage as a
share of the core's volume with one density throughout, so the solid part
reaches $(1 - f/100)^{1/3}$ of the core's radius: 0.34 for Earth, against a
real 0.35.

## How it's used here

Passed (as a 0-1 fraction) to `magnetism.dynamo_magnetic_moment`, a
Busse-type scaling on core density, rotation rate and core radius,
calibrated against Earth: 7.48×10²² A·m² against a real 7.75×10²², giving
a 28.9 µT equatorial surface field against a real 31 µT.
