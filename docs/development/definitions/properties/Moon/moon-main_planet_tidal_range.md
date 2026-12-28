---
tags:
title: Moon.main_planet_tidal_range (computed)
cover:
draft: false
updated: 2026-12-28T21:00:00
ai-written: true
---
The [tide](https://en.wikipedia.org/wiki/Tidal_force) the parent planet
raises on this moon's own surface, from low to high water, at **(min, max)**:
min at aphelion, max at perihelion.

$$
\Delta h = \frac{3}{2} \, \frac{M}{m} \left(\frac{r}{d}\right)^{3} r
$$

where $M$ is the planet's mass, $m$ and $r$ this moon's mass and radius, and
$d$ the distance between them. The equilibrium tide stands
$\frac{M}{m}(r/d)^3 r$ above the mean level under the planet and half of that
below it a quarter turn away, which gives the factor 3/2. After the
[Worldbuilding Pasta post on multiple-moon tides](https://worldbuildingpasta.blogspot.com/2024/05/hurried-thoughts-multiple-moon-tides.html).

For our Moon 16.7 to 23.2 m. The tide this moon raises on the planet is
[[moon-tidal_range_on_planet|tidal_range_on_planet]].
