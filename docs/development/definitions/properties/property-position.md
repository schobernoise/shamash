---
tags:
title: position
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
An `(x, y, z)` position in metres, meant for straight-line distance
between two entities (`math.dist(a.position, b.position)`).

**Not populated by anything today.** In practice this is always empty.
Every distance this app actually computes — a planet's distance from its
star, a moon's from its planet, apparent size/brightness/magnitude — is
derived from orbital elements (`semi_major_axis`, `eccentricity`) via
`perihelion_distance`/`aphelion_distance` instead, not from Cartesian
coordinates. Setting this field currently has no effect on any
calculation.
