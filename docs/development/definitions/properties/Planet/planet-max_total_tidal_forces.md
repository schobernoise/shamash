---
tags:
title: Planet.max_total_tidal_forces (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Peak tidal acceleration gradient from the star plus every moon in
`moons`, combined. From the spreadsheet's own scale: **<1** = milder
tides than Earth's, **~1** = about the same, **>1** = more extreme.

$$
\left(\frac{dg}{dr}\right)_{\text{total}} = \left(\frac{dg}{dr}\right)_{\text{star, max}} + \sum_{\text{moons}} \left(\frac{dg}{dr}\right)_{\text{moon, max}}
$$

Starts from `main_star_tidal_forces`'s max (perihelion) value, then adds
each moon's `main_planet_tidal_forces` max on top — this is the one
calculation that actually reads the `moons` list.
