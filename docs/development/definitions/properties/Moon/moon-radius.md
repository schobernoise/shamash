---
tags:
title: Moon.radius (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Radius, from `mass` and `density`, treating the moon as a uniform sphere:

$$
R = \left(\frac{3M}{4\pi\rho}\right)^{1/3}
$$

Same input/derived split as `Planet.density`/`Planet.radius`. Major moons
(the ones worth modelling tidal effects for) typically exceed 0.173 R☾;
our Moon defines that scale at exactly 1 R☾ = 1736.4 km.
