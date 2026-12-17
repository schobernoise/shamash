---
tags:
title: Moon.main_planet_tidal_range (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The equilibrium [tidal](https://en.wikipedia.org/wiki/Tidal_force) bulge
the parent planet raises on this moon's own surface, at **(min, max)**
distance:

$$
h = \frac{m}{M} \left(\frac{r}{d}\right)^{3} r
$$

where $m$ is the planet's mass, $M$ this moon's mass, $r$ this moon's own
radius, and $d$ the orbital distance (aphelion for the min, perihelion
for the max). From the
[Worldbuilding Pasta post on multiple-moon tides](https://worldbuildingpasta.blogspot.com/2024/05/hurried-thoughts-multiple-moon-tides.html)
this repo's tidal formulas are ported from directly (named in the
`naturedynamics` source itself). Distinct from
`tidal_force`/`main_planet_tidal_forces`, which are the gradient of the
pull rather than the resulting bulge height.
