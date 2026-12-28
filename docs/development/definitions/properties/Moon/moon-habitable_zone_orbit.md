---
tags:
title: Moon.habitable_zone_orbit (computed)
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
`Star.habitable_zone`, edges included. A moon is judged by its planet's orbit around the star, since that is what sets the starlight it gets.

This value is a check only. The `habitable_zone` factor in
`habitability` scores one distance, the circle with the orbit's mean light.
