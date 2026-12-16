---
tags:
title: Planet.gravity (computed)
cover:
draft: false
updated: 2026-12-11T19:36:42
---
Gravitational acceleration at `height_observer` above the ground:

$$
g = \frac{GM}{(R + h)^{2}}
$$

not at the surface itself, which is `surface_gravity` instead. Used
together with `radius` to give `horizon_distance` a physically consistent
vantage point.
