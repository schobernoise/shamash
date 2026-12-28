---
tags:
title: Planet.max_total_tidal_forces (computed)
cover:
draft: false
updated: 2026-12-28T21:00:00
ai-written: true
---
Peak tidal acceleration on this planet from its star plus every moon in
`moons`, all pulling along one line at their closest:

$$
a_{\text{total}} = a_{\text{star, max}} + \sum_{\text{moons}} a_{\text{moon, max}}
$$

from the max (perihelion) values of
[[planet-main_star_tidal_forces|main_star_tidal_forces]] and of each moon's
[[moon-tidal_force_on_planet|tidal_force_on_planet]]. Earth: 1.83 · 10⁻⁶ m/s²,
71% of it from the Moon.
