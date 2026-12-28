---
tags:
title: Moon.main_planet_tidal_period (computed)
cover:
draft: false
updated: 2026-12-28T21:00:00
ai-written: true
---
Time from one high tide to the next on the planet: half the time it takes to
turn once under this moon, since there is a high tide on both sides.

$$
T_{\text{tide}} = \left|\frac{T_{\text{day}} \cdot T_{\text{month}}}{2(T_{\text{month}} - T_{\text{day}})}\right|
$$

from the parent planet's `rotation_period` ($T_{\text{day}}$) and this moon's
`orbital_period` ($T_{\text{month}}$). A planet with an `axial_tilt` above
90° spins backwards, a moon whose orbit has an `inclination` above 90° orbits
backwards; either counts as a negative period.

Earth and our Moon: 12.42 h. With the same Moon on a backward orbit it would
be 11.55 h. When the planet turns as fast as the moon orbits, the tide stands
still and there is no period.
