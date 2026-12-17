---
tags:
title: Planet.main_star_tidal_forces (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
[Tidal force](https://en.wikipedia.org/wiki/Tidal_force) gradient this
planet experiences from its star alone, at **(min, max)**:

$$
\frac{dg}{dr} = \frac{2GM_{\text{star}} R_{\text{planet}}}{d^{3}}
$$

evaluated at aphelion (min) and perihelion (max) distance $d$. The same
formula as `Moon.tidal_force`, with the star in place of the planet. The
starting point `max_total_tidal_forces` adds every moon's own
contribution on top of.
