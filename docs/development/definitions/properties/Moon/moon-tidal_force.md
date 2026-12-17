---
tags:
title: Moon.tidal_force (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
[Tidal force](https://en.wikipedia.org/wiki/Tidal_force) gradient this
moon experiences **from the parent planet**:

$$
\frac{dg}{dr} = \frac{2GM_{\text{planet}} R_{\text{moon}}}{d^{3}}
$$

evaluated at the orbit's `semi_major_axis` ($d$) as a representative
distance — the actual distance varies between perihelion and aphelion,
but there's no current-time/epoch model to pick an exact point in the
orbit (the same limitation `Orbit.true_anomaly` has).

Essentially the same quantity as `main_planet_tidal_forces`, just
evaluated at one representative distance instead of the (min, max) pair.

