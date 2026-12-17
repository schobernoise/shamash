---
tags:
title: Orbit.orbital_period (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
One full orbit's duration — by definition, one local year for whatever
occupies this orbit — via
[Kepler's third law](https://en.wikipedia.org/wiki/Kepler%27s_laws_of_planetary_motion#Third_law):

$$
T = 2\pi \sqrt{\frac{a^{3}}{GM}}
$$

from `semi_major_axis` ($a$) and the parent body's `mass` ($M$). A
heavier parent or a smaller orbit both shorten the period.
