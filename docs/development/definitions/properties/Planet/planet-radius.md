---
tags:
title: Planet.radius (computed)
cover:
draft: false
updated: 2026-12-11T19:36:42
---
Radius, treating the planet as a uniform sphere:

$$
R = \left(\frac{3M}{4\pi\rho}\right)^{1/3}
$$

from `mass` and `density`. Computed, not an input — the opposite
direction from the original spreadsheet, where radius is typed in and
density falls out. See `Planet.density` for why this app runs it the
other way.
