---
tags:
title: Planet.polar_circle_latitude (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Poleward of this latitude the star stays above the horizon for at least one
full day at midsummer, and below it at midwinter:

$$
\varphi_{\text{polar}} = 90^\circ - \varphi_{\text{tropic}}
$$

Earth: 66.56°. For a tilt above 45° the polar circles lie closer to the
equator than the tropics do.

Ignores refraction and the star's apparent size, both of which push the
real midnight-sun boundary about half a degree further from the pole.

Raises `MissingModelDataError` if `axial_tilt` is not set.
