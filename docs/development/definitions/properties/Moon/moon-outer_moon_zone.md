---
tags:
title: Moon.outer_moon_zone (computed)
cover:
draft: false
updated: 2026-12-29T12:00:00
ai-written: true
---
Farthest stable distance from the parent planet: half the
[Hill radius](https://en.wikipedia.org/wiki/Hill_sphere) of the planet
with respect to its own star:

$$
r_{\text{Hill}} = d \left(\frac{M_{\text{planet}}}{3 M_{\text{star}}}\right)^{1/3}, \qquad
r_{\text{outer}} = 0.5 \cdot r_{\text{Hill}}
$$

the region where the planet's gravity dominates over the star's tidal
pull. Uses the planet's perihelion distance $d$ (the worst case, where
the Hill sphere is smallest) and a 0.5 prograde-stability factor.

The bar in the moon's Foundation marks it as *half the Hill radius*.

This is the threshold `stable` compares the orbit's aphelion against. For
multiple major moons, they should be spaced at least 10 planetary radii
apart from each other within this zone.
