---
tags:
title: Orbit.v_periapsis, v_apoapsis (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The orbital speeds at the orbit's two ends, via the
[vis-viva equation](https://en.wikipedia.org/wiki/Vis-viva_equation):

$$
v = \sqrt{GM\left(\frac{2}{r} - \frac{1}{a}\right)}
$$

- `v_periapsis`: at $r = $ `perihelion_distance` (closest approach), the fastest point of the orbit.
- `v_apoapsis`: at $r = $ `aphelion_distance` (farthest point), the slowest.

Higher eccentricity pulls the two apart; a circular orbit (eccentricity 0)
makes them equal.
