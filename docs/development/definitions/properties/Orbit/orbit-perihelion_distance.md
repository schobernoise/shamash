---
tags:
title: Orbit.perihelion_distance (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Closest distance to the parent body — the
[periapsis](https://en.wikipedia.org/wiki/Apsis):

$$
q = a(1 - e)
$$

from `semi_major_axis` ($a$) and `eccentricity` ($e$). Element 0 of every
`(perihelion, aphelion)` pair computed
elsewhere in the app — `surface_temperature`, `apparent_size`,
`apparent_brightness`, tidal forces — so it's consistently the
closest/brightest/hottest end of the year.

For habitable Earth-like planets, this should fall within the star's
`habitable_zone`.
