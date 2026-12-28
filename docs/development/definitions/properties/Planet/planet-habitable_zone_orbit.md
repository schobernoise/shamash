---
tags:
title: Planet.habitable_zone_orbit (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Whether the star's `habitable_zone` holds this body's orbit at
(periapsis, apoapsis), as two booleans. An eccentric orbit can dip inside
the zone's inner edge at periapsis or leave its outer edge at apoapsis,
even when the semi-major axis lies inside. Artifexian's spreadsheet checks
the same two ends.

## How it's computed

The orbit's `perihelion_distance` a(1 − e) and `aphelion_distance`
a(1 + e) are each compared with the (inner, outer) edges of
`Star.habitable_zone`, edges included. Earth reads (true, true): 0.983 and 1.017 AU, inside Sol's 0.951–1.677 AU.

This value is a check only. The `habitable_zone` factor in
`habitability` scores one distance, the circle with the orbit's mean light.
